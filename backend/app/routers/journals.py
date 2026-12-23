"""LIVE Academic Journal Search & Citation API router."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Header, HTTPException

from app.config import get_settings, load_brand_config
from app.db import DEMO_USER_ID, ensure_demo_user, get_connection
from app.schemas.models import JournalSearchRequest, JournalSearchResponse
from app.services.credit_service import (
    DailyFupExceededError,
    InsufficientCreditsError,
    WalletNotFoundError,
    consume_user_credits,
    evaluate_credit_guard,
)
from app.services.journal_service import (
    ETHICS_REMINDER,
    JournalUpstreamError,
    search_live_journals,
)

router = APIRouter(prefix="/api/journals", tags=["journals"])

VALID_STYLES = {"apa7", "ieee", "harvard"}
VALID_SORTS = {"relevance", "newest", "most_cited"}


def _get_wallet_snapshot(db_path, user_id: str) -> tuple[int, int, int]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT balance, daily_used, daily_cap FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    if row is None:
        raise WalletNotFoundError(f"Dompet kredit tidak ditemukan untuk akun ini.")
    return int(row["balance"]), int(row["daily_used"]), int(row["daily_cap"])


@router.post("/search", response_model=JournalSearchResponse)
def search_journals_endpoint(
    payload: JournalSearchRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> JournalSearchResponse:
    query = (payload.query or "").strip()
    if not query:
        raise HTTPException(
            status_code=400,
            detail="Ketik topik atau beberapa kata kunci skripsi Anda dulu ya sebelum mulai mencari.",
        )

    style = (payload.style or "apa7").strip().lower()
    if style not in VALID_STYLES:
        raise HTTPException(
            status_code=400,
            detail="Pilihan gaya daftar pustaka tidak dikenal. Pilih APA 7, IEEE, atau Harvard.",
        )

    sort_by = (payload.sortBy or "relevance").strip().lower()
    if sort_by not in VALID_SORTS:
        raise HTTPException(
            status_code=400,
            detail="Pilihan urutan hasil tidak dikenal. Pilih Paling Relevan, Terbaru, atau Paling Banyak Dikutip.",
        )

    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)

    # 1. Tentukan user efektif (userId eksplisit / header / demo lokal)
    effective_user_id = (payload.userId or x_user_id or "").strip()
    if not effective_user_id or effective_user_id == DEMO_USER_ID:
        free_plan = next((p for p in brand_config.pricingPlans if p.code == "free"), None)
        ensure_demo_user(
            settings.sqlite_db_path,
            initial_credits=free_plan.creditsQuota if free_plan else 20,
            daily_cap=free_plan.dailyFairUseCap if free_plan else 10,
        )
        effective_user_id = DEMO_USER_ID

    # 2. Pre-check saldo kredit & FUP SEBELUM memanggil OpenAlex/CrossRef
    try:
        current_balance, daily_used, daily_cap = _get_wallet_snapshot(
            settings.sqlite_db_path, effective_user_id
        )
    except WalletNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    guard_result = evaluate_credit_guard(
        brand_config=brand_config,
        current_balance=current_balance,
        daily_used=daily_used,
        daily_cap=daily_cap,
        feature_code="journal_doi_search",
        quantity=1,
    )
    if not guard_result.allowed:
        if guard_result.reasonCode == "INSUFFICIENT_CREDITS":
            raise HTTPException(
                status_code=402,
                detail={
                    "code": "INSUFFICIENT_CREDITS",
                    "message": (
                        f"Pencarian jurnal asli membutuhkan {guard_result.requiredCredits} kredit, "
                        f"sedangkan sisa kredit Anda saat ini {guard_result.currentBalance} kredit. "
                        f"Isi ulang kapan saja mulai Paket Kepepet Rp 29.000 via QRIS."
                    ),
                    "requiredCredits": guard_result.requiredCredits,
                    "currentBalance": guard_result.currentBalance,
                    "shortfallCredits": guard_result.shortfallCredits,
                },
            )
        raise HTTPException(
            status_code=429,
            detail={
                "code": "DAILY_FUP_EXCEEDED",
                "message": (
                    f"Batas pemakaian wajar harian Anda sudah tercapai "
                    f"({guard_result.dailyUsed}/{guard_result.dailyCap} kredit hari ini). "
                    f"Anda bisa lanjut lagi besok atau naikkan paket untuk kuota harian lebih lega."
                ),
                "dailyUsed": guard_result.dailyUsed,
                "dailyCap": guard_result.dailyCap,
                "requiredCredits": guard_result.requiredCredits,
            },
        )

    # 3. Jalankan pencarian LIVE ke OpenAlex & CrossRef (0 halusinasi DOI)
    try:
        articles = search_live_journals(
            query=query,
            limit=payload.limit,
            year_from=payload.yearFrom,
            sort_by=sort_by,
        )
    except JournalUpstreamError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # 4. Aturan Bisnis Resmi: 0 hasil = 0 kredit terpotong; >0 hasil = potong 2 kredit
    if not articles:
        return JournalSearchResponse(
            query=query,
            style=style,
            yearFrom=payload.yearFrom,
            totalFound=0,
            creditsDebited=0,
            creditsRemaining=current_balance,
            ethicsReminder=ETHICS_REMINDER,
            emptyStateMessage=(
                "Belum ditemukan jurnal yang cocok untuk kata kunci ini. "
                "Tenang, kredit Anda tidak terpotong (0 kredit). "
                "Coba persingkat kata kunci menjadi 2-4 kata inti, perluas rentang tahun terbit, "
                "atau coba padanan bahasa Inggris."
            ),
            results=[],
        )

    try:
        receipt = consume_user_credits(
            db_path=settings.sqlite_db_path,
            brand_config=brand_config,
            user_id=effective_user_id,
            feature_code="journal_doi_search",
            quantity=1,
            reference_id="journal-search",
            description=f"Cari Jurnal DOI ({len(articles)} hasil) - {query[:60]}",
        )
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "INSUFFICIENT_CREDITS",
                "message": (
                    f"Pencarian jurnal asli membutuhkan {exc.required_credits} kredit, "
                    f"sedangkan sisa kredit Anda saat ini {exc.current_balance} kredit."
                ),
                "requiredCredits": exc.required_credits,
                "currentBalance": exc.current_balance,
                "shortfallCredits": exc.shortfall_credits,
            },
        ) from exc
    except DailyFupExceededError as exc:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "DAILY_FUP_EXCEEDED",
                "message": "Batas pemakaian wajar harian Anda sudah tercapai.",
                "dailyUsed": exc.daily_used,
                "dailyCap": exc.daily_cap,
                "requiredCredits": exc.required_credits,
            },
        ) from exc

    return JournalSearchResponse(
        query=query,
        style=style,
        yearFrom=payload.yearFrom,
        totalFound=len(articles),
        creditsDebited=receipt.credits_debited,
        creditsRemaining=receipt.balance_after,
        ethicsReminder=ETHICS_REMINDER,
        emptyStateMessage=None,
        results=articles,
    )

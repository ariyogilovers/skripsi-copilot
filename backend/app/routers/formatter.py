"""Campus profiles and Auto-Format .docx API endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, Header, HTTPException, Response, UploadFile

from app.config import get_settings, load_brand_config, load_campus_profiles
from app.db import DEMO_USER_ID, ensure_demo_user
from app.schemas.models import CampusesResponse, DemoWalletResponse
from app.services.credit_service import (
    DailyFupExceededError,
    InsufficientCreditsError,
    WalletNotFoundError,
    consume_user_credits,
    get_feature_rule,
)
from app.services.docx_formatter import (
    InvalidDocxError,
    InvalidProfileError,
    format_docx_bytes,
    resolve_format_profile,
)

router = APIRouter(prefix="/api", tags=["formatter"])


@router.get("/campuses", response_model=CampusesResponse)
def list_campuses() -> CampusesResponse:
    settings = get_settings()
    config = load_campus_profiles(settings.campus_profiles_path)
    return CampusesResponse(
        total=len(config.campuses),
        campuses=config.campuses,
        customModeDefaults=config.customModeDefaults,
        customConstraints=config.customConstraints,
    )


@router.get("/demo/wallet", response_model=DemoWalletResponse)
def get_demo_wallet() -> DemoWalletResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    free_plan = next((p for p in brand_config.pricingPlans if p.code == "free"), None)
    initial_credits = free_plan.creditsQuota if free_plan else 20
    daily_cap = free_plan.dailyFairUseCap if free_plan else 10
    wallet = ensure_demo_user(
        settings.sqlite_db_path,
        initial_credits=initial_credits,
        daily_cap=daily_cap,
    )
    rule = get_feature_rule(brand_config, "auto_format_docx")
    journal_rule = get_feature_rule(brand_config, "journal_doi_search")
    outline_rule = get_feature_rule(brand_config, "outline_generator")
    copilot_rule = get_feature_rule(brand_config, "chapter_copilot")
    revision_rule = get_feature_rule(brand_config, "revision_lab")
    spreadsheet_rule = get_feature_rule(brand_config, "spreadsheet_analysis")
    return DemoWalletResponse(
        userId=str(wallet["user_id"]),
        planCode=str(wallet["plan_code"]),
        balance=int(wallet["balance"]),
        dailyUsed=int(wallet["daily_used"]),
        dailyCap=int(wallet["daily_cap"]),
        autoFormatCost=rule.costCredits,
        journalSearchCost=journal_rule.costCredits,
        outlineGeneratorCost=outline_rule.costCredits,
        chapterCopilotCost=copilot_rule.costCredits,
        revisionLabCost=revision_rule.costCredits,
        spreadsheetAnalysisCost=spreadsheet_rule.costCredits,
    )


@router.post("/format/docx")
async def format_docx_endpoint(
    file: UploadFile = File(...),
    campus_code: str = Form("ui"),
    user_id: Optional[str] = Form(None),
    margin_top_cm: Optional[float] = Form(None),
    margin_left_cm: Optional[float] = Form(None),
    margin_bottom_cm: Optional[float] = Form(None),
    margin_right_cm: Optional[float] = Form(None),
    font_name: Optional[str] = Form(None),
    font_size_pt: Optional[int] = Form(None),
    line_spacing: Optional[float] = Form(None),
    x_user_id: Optional[str] = Header(default=None),
) -> Response:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    campus_config = load_campus_profiles(settings.campus_profiles_path)

    # 1. Validasi profil & file SEBELUM memotong kredit (kredit aman jika file tidak valid)
    try:
        profile = resolve_format_profile(
            config=campus_config,
            campus_code=campus_code,
            margin_top_cm=margin_top_cm,
            margin_left_cm=margin_left_cm,
            margin_bottom_cm=margin_bottom_cm,
            margin_right_cm=margin_right_cm,
            font_name=font_name,
            font_size_pt=font_size_pt,
            line_spacing=line_spacing,
        )
    except InvalidProfileError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    raw_bytes = await file.read()
    filename = file.filename or "naskah.docx"

    try:
        result = format_docx_bytes(
            source_bytes=raw_bytes,
            original_filename=filename,
            profile=profile,
        )
    except InvalidDocxError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # 2. Tentukan user efektif (mendukung user_id eksplisit / header / demo lokal)
    effective_user_id = (user_id or x_user_id or "").strip()
    if not effective_user_id or effective_user_id == DEMO_USER_ID:
        free_plan = next((p for p in brand_config.pricingPlans if p.code == "free"), None)
        ensure_demo_user(
            settings.sqlite_db_path,
            initial_credits=free_plan.creditsQuota if free_plan else 20,
            daily_cap=free_plan.dailyFairUseCap if free_plan else 10,
        )
        effective_user_id = DEMO_USER_ID

    # 3. Potong 5 kredit via CreditGuard atomik (tolak tegas bila saldo kurang / FUP penuh)
    try:
        receipt = consume_user_credits(
            db_path=settings.sqlite_db_path,
            brand_config=brand_config,
            user_id=effective_user_id,
            feature_code="auto_format_docx",
            quantity=1,
            reference_id=f"fmt-{profile.code}",
            description=f"Auto-Format .docx ({profile.campusName}) - {filename}",
        )
    except WalletNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "INSUFFICIENT_CREDITS",
                "message": (
                    f"Kredit Anda belum cukup untuk memproses langkah ini. "
                    f"Langkah ini membutuhkan {exc.required_credits} kredit, "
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
                "message": (
                    f"Batas pemakaian wajar harian Anda sudah tercapai "
                    f"({exc.daily_used}/{exc.daily_cap} kredit hari ini). "
                    f"Anda bisa lanjut lagi besok atau naikkan paket untuk kuota harian lebih lega."
                ),
                "dailyUsed": exc.daily_used,
                "dailyCap": exc.daily_cap,
                "requiredCredits": exc.required_credits,
            },
        ) from exc

    headers = {
        "Content-Disposition": f'attachment; filename="{result.output_filename}"',
        "X-Campus-Code": result.campus_code,
        "X-Campus-Name": result.campus_name,
        "X-Credits-Debited": str(receipt.credits_debited),
        "X-Credits-Remaining": str(receipt.balance_after),
        "X-Chapters-Detected": str(result.chapter_count),
    }
    return Response(
        content=result.content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )

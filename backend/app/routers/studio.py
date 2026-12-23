"""Skripsi Studio REST endpoints (/api/projects CRUD, outline generator, chapters, references)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Header, HTTPException, UploadFile, status

from app.config import get_settings, load_brand_config
from app.db import DEMO_USER_ID, ensure_demo_user
from app.schemas.models import (
    ChapterCopilotRequest,
    ChapterCopilotResponse,
    ChapterImportDocxResponse,
    ChapterReviseRequest,
    ChapterReviseResponse,
    ChapterUpdateRequest,
    ChapterUpdateResponse,
    OutlineGenerateRequest,
    OutlineGenerateResponse,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectListResponse,
    ProjectReferenceCreateRequest,
    ProjectUpdateRequest,
    ReferenceDeleteResponse,
    ReferenceSaveResponse,
)
from app.services.credit_service import (
    DailyFupExceededError,
    InsufficientCreditsError,
    WalletNotFoundError,
)
from app.services.studio_service import (
    ProjectNotFoundError,
    StudioValidationError,
    create_project,
    generate_project_outline,
    get_project_detail,
    list_projects,
    delete_project_reference,
    import_docx_to_chapter,
    run_chapter_copilot,
    run_chapter_revision,
    save_project_reference,
    update_chapter_content,
    update_project,
)

router = APIRouter(prefix="/api/projects", tags=["studio"])


def _resolve_effective_user(
    x_user_id: Optional[str],
    body_user_id: Optional[str] = None,
) -> str:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    effective_user = (body_user_id or x_user_id or "").strip() or DEMO_USER_ID
    if effective_user == DEMO_USER_ID:
        free_plan = next((p for p in brand_config.pricingPlans if p.code == "free"), None)
        ensure_demo_user(
            settings.sqlite_db_path,
            initial_credits=free_plan.creditsQuota if free_plan else 20,
            daily_cap=free_plan.dailyFairUseCap if free_plan else 10,
        )
    return effective_user


@router.get("", response_model=ProjectListResponse)
def list_projects_endpoint(
    x_user_id: Optional[str] = Header(default=None),
) -> ProjectListResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    projects = list_projects(settings.sqlite_db_path, user_id)
    return ProjectListResponse(total=len(projects), projects=projects)


@router.post("", response_model=ProjectDetailResponse, status_code=status.HTTP_201_CREATED)
def create_project_endpoint(
    payload: ProjectCreateRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> ProjectDetailResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id, payload.userId)
    try:
        return create_project(settings.sqlite_db_path, user_id, payload)
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project_endpoint(
    project_id: str,
    x_user_id: Optional[str] = Header(default=None),
) -> ProjectDetailResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    try:
        return get_project_detail(settings.sqlite_db_path, user_id, project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{project_id}", response_model=ProjectDetailResponse)
def update_project_endpoint(
    project_id: str,
    payload: ProjectUpdateRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> ProjectDetailResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    try:
        return update_project(settings.sqlite_db_path, user_id, project_id, payload)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{project_id}/generate-outline", response_model=OutlineGenerateResponse)
def generate_outline_endpoint(
    project_id: str,
    payload: Optional[OutlineGenerateRequest] = None,
    x_user_id: Optional[str] = Header(default=None),
) -> OutlineGenerateResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    req = payload or OutlineGenerateRequest()
    user_id = _resolve_effective_user(x_user_id, req.userId)
    try:
        return generate_project_outline(
            db_path=settings.sqlite_db_path,
            brand_config=brand_config,
            user_id=user_id,
            project_id=project_id,
            payload=req,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WalletNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "INSUFFICIENT_CREDITS",
                "message": (
                    f"Penyusunan judul dan kerangka Bab I-V membutuhkan {exc.required_credits} kredit, "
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
                "message": "Batas pemakaian wajar harian Anda sudah tercapai untuk hari ini.",
                "dailyUsed": exc.daily_used,
                "dailyCap": exc.daily_cap,
                "requiredCredits": exc.required_credits,
            },
        ) from exc


@router.put("/{project_id}/chapters/{chapter_number}", response_model=ChapterUpdateResponse)
def update_chapter_endpoint(
    project_id: str,
    chapter_number: int,
    payload: ChapterUpdateRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> ChapterUpdateResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    try:
        return update_chapter_content(
            db_path=settings.sqlite_db_path,
            user_id=user_id,
            project_id=project_id,
            chapter_number=chapter_number,
            payload=payload,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{project_id}/references", response_model=ReferenceSaveResponse)
def save_reference_endpoint(
    project_id: str,
    payload: ProjectReferenceCreateRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> ReferenceSaveResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    try:
        return save_project_reference(
            db_path=settings.sqlite_db_path,
            user_id=user_id,
            project_id=project_id,
            payload=payload,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{project_id}/chapters/{chapter_number}/copilot", response_model=ChapterCopilotResponse)
def chapter_copilot_endpoint(
    project_id: str,
    chapter_number: int,
    payload: ChapterCopilotRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> ChapterCopilotResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    user_id = _resolve_effective_user(x_user_id, payload.userId)
    try:
        return run_chapter_copilot(
            db_path=settings.sqlite_db_path,
            brand_config=brand_config,
            user_id=user_id,
            project_id=project_id,
            chapter_number=chapter_number,
            payload=payload,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WalletNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "INSUFFICIENT_CREDITS",
                "message": (
                    f"Bantuan tulis subbab membutuhkan {exc.required_credits} kredit, "
                    f"sedangkan sisa kredit Anda saat ini {exc.current_balance} kredit. "
                    "Tenang, seluruh naskah Anda tetap tersimpan aman."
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
                "message": "Batas pemakaian wajar harian Anda sudah penuh hari ini. Kredit Anda tidak terpotong.",
                "dailyUsed": exc.daily_used,
                "dailyCap": exc.daily_cap,
                "requiredCredits": exc.required_credits,
            },
        ) from exc


@router.post("/{project_id}/chapters/{chapter_number}/revise", response_model=ChapterReviseResponse)
def chapter_revise_endpoint(
    project_id: str,
    chapter_number: int,
    payload: ChapterReviseRequest,
    x_user_id: Optional[str] = Header(default=None),
) -> ChapterReviseResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    user_id = _resolve_effective_user(x_user_id, payload.userId)
    try:
        return run_chapter_revision(
            db_path=settings.sqlite_db_path,
            brand_config=brand_config,
            user_id=user_id,
            project_id=project_id,
            chapter_number=chapter_number,
            payload=payload,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except WalletNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "INSUFFICIENT_CREDITS",
                "message": (
                    f"Satu sesi Lab Revisi membutuhkan {exc.required_credits} kredit, "
                    f"sedangkan sisa kredit Anda saat ini {exc.current_balance} kredit. "
                    "Tenang, seluruh naskah Anda tetap tersimpan aman."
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
                "message": "Batas pemakaian harian Anda sudah penuh hari ini. Tenang, kredit Anda tidak terpotong.",
                "dailyUsed": exc.daily_used,
                "dailyCap": exc.daily_cap,
                "requiredCredits": exc.required_credits,
            },
        ) from exc


@router.post("/{project_id}/chapters/{chapter_number}/import-docx", response_model=ChapterImportDocxResponse)
async def import_docx_chapter_endpoint(
    project_id: str,
    chapter_number: int,
    file: UploadFile = File(...),
    x_user_id: Optional[str] = Header(default=None),
) -> ChapterImportDocxResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    raw_bytes = await file.read()
    try:
        return import_docx_to_chapter(
            db_path=settings.sqlite_db_path,
            user_id=user_id,
            project_id=project_id,
            chapter_number=chapter_number,
            file_name=file.filename or "dokumen.docx",
            raw_bytes=raw_bytes,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StudioValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{project_id}/references/{ref_id}", response_model=ReferenceDeleteResponse)
def delete_reference_endpoint(
    project_id: str,
    ref_id: str,
    x_user_id: Optional[str] = Header(default=None),
) -> ReferenceDeleteResponse:
    settings = get_settings()
    user_id = _resolve_effective_user(x_user_id)
    try:
        return delete_project_reference(
            db_path=settings.sqlite_db_path,
            user_id=user_id,
            project_id=project_id,
            ref_id=ref_id,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

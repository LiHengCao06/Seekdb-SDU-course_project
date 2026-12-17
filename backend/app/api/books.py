"""Admin catalog routers (books, authors, categories, search-sync jobs).

Owned by member B. Register with ``app.include_router(books.router)`` in
backend/app/main.py (lead keeps main.py). Existing reader routes
GET /api/books, GET /api/books/{id}, GET /api/categories stay in portal.py.
"""
from datetime import datetime
import logging
import re
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.errors import ApiError
from ..schemas import BookPage, BookView, Label
from ..security.dependencies import current_user, require_admin, require_csrf

logger = logging.getLogger("library.catalog")

PositiveId = Annotated[int, Field(strict=True, gt=0)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def normalize_isbn(value):
    if value is None:
        return None
    raw = value.replace("-", "").replace(" ", "").upper()
    if not raw:
        return None
    if len(raw) == 10:
        if not re.fullmatch(r"\d{9}[\dX]", raw):
            raise ValueError("ISBN-10 格式不正确")
        total = sum((10 - index) * (10 if char == "X" else int(char)) for index, char in enumerate(raw))
        if total % 11 != 0:
            raise ValueError("ISBN-10 校验位不正确")
        return raw
    if len(raw) == 13:
        if not raw.isdigit():
            raise ValueError("ISBN-13 格式不正确")
        total = sum(int(char) * (1 if index % 2 == 0 else 3) for index, char in enumerate(raw))
        if total % 10 != 0:
            raise ValueError("ISBN-13 校验位不正确")
        return raw
    raise ValueError("ISBN 应为 10 位或 13 位")


class BookCreate(StrictInput):
    title: str = Field(min_length=1, max_length=255)
    isbn: str | None = Field(default=None, max_length=20)
    category_id: PositiveId
    author_ids: list[PositiveId] = Field(min_length=1, max_length=20)
    summary: str = Field(min_length=1, max_length=4000)
    total_copies: int = Field(strict=True, ge=1, le=100000)

    @field_validator("isbn")
    @classmethod
    def check_isbn(cls, value):
        return normalize_isbn(value)


class BookPatch(StrictInput):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    isbn: str | None = Field(default=None, max_length=20)
    category_id: PositiveId | None = None
    author_ids: list[PositiveId] | None = Field(default=None, min_length=1, max_length=20)
    summary: str | None = Field(default=None, min_length=1, max_length=4000)

    @field_validator("title", "category_id", "author_ids", "summary")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("Explicit null is not supported")
        return value

    @field_validator("isbn")
    @classmethod
    def check_isbn(cls, value):
        return normalize_isbn(value)


class InventoryAdjustInput(StrictInput):
    delta: int = Field(strict=True, ge=-100000, le=100000)
    reason: str = Field(min_length=1, max_length=200)

    @field_validator("delta")
    @classmethod
    def non_zero(cls, value):
        if value == 0:
            raise ValueError("调整数量不能为 0")
        return value


class AuthorInput(StrictInput):
    name: str = Field(min_length=1, max_length=120)


class CategoryInput(StrictInput):
    name: str = Field(min_length=1, max_length=100)


class SyncJobView(BaseModel):
    id: int
    book_id: int
    book_title: str | None = None
    target_version: int
    operation: str
    state: str
    retry_count: int
    last_error: str | None = None
    created_at: datetime


class SyncJobPage(BaseModel):
    items: list[SyncJobView]
    total: int
    page: int
    page_size: int


class SyncStatusView(BaseModel):
    counts: dict[str, int]
    total: int


class SyncRetryView(BaseModel):
    id: int
    state: str
    retry_count: int
    last_error: str | None = None


class SyncRebuildView(BaseModel):
    enqueued: int
    active: int
    inactive: int


router = APIRouter(prefix="/api", tags=["catalog-admin"])


def _catalog(request: Request):
    service = request.app.state.integrations.catalog
    if not getattr(type(service), "supports_admin", False):
        raise ApiError(503, "MODULE_NOT_CONNECTED", "图书管理服务尚未接入，请稍后再试")
    return service


# ---------------- books ----------------

@router.get("/admin/books", response_model=BookPage)
def admin_list_books(request: Request, user=Depends(require_admin),
                     q: str = Query(default="", max_length=200),
                     category_id: int | None = Query(default=None, gt=0),
                     author_id: int | None = Query(default=None, gt=0),
                     status: str | None = Query(default=None, pattern="^(ACTIVE|INACTIVE)$"),
                     page: int = Query(default=1, ge=1),
                     page_size: int = Query(default=20, ge=1, le=100)):
    return _catalog(request).admin_list_books(
        q=q, category_id=category_id, author_id=author_id, status=status,
        page=page, page_size=page_size,
    )


@router.post("/books", response_model=BookView, status_code=201,
             dependencies=[Depends(require_admin), Depends(require_csrf)])
def create_book(payload: BookCreate, request: Request):
    return _catalog(request).create_book(payload.model_dump())


@router.patch("/books/{book_id}", response_model=BookView,
              dependencies=[Depends(require_admin), Depends(require_csrf)])
def patch_book(payload: BookPatch, request: Request, book_id: int = Path(gt=0)):
    return _catalog(request).update_book(book_id, payload.model_dump(exclude_unset=True))


@router.delete("/books/{book_id}", response_model=BookView,
               dependencies=[Depends(require_admin), Depends(require_csrf)])
def deactivate_book(request: Request, book_id: int = Path(gt=0)):
    return _catalog(request).deactivate_book(book_id)


@router.post("/books/{book_id}/inventory-adjustments", response_model=BookView,
             dependencies=[Depends(require_admin), Depends(require_csrf)])
def adjust_inventory(payload: InventoryAdjustInput, request: Request, book_id: int = Path(gt=0)):
    logger.info("inventory adjustment book=%s delta=%s reason=%s", book_id, payload.delta, payload.reason)
    return _catalog(request).adjust_inventory(book_id, payload.delta, payload.reason)


# ---------------- authors ----------------

@router.get("/authors", response_model=list[Label])
def list_authors(request: Request, user=Depends(current_user),
                 q: str = Query(default="", max_length=120)):
    return _catalog(request).authors(q)


@router.post("/authors", response_model=Label, status_code=201,
             dependencies=[Depends(require_admin), Depends(require_csrf)])
def create_author(payload: AuthorInput, request: Request):
    return _catalog(request).create_author(payload.name)


@router.patch("/authors/{author_id}", response_model=Label,
              dependencies=[Depends(require_admin), Depends(require_csrf)])
def rename_author(payload: AuthorInput, request: Request, author_id: int = Path(gt=0)):
    return _catalog(request).rename_author(author_id, payload.name)


@router.delete("/authors/{author_id}", status_code=204,
               dependencies=[Depends(require_admin), Depends(require_csrf)])
def delete_author(request: Request, author_id: int = Path(gt=0)):
    _catalog(request).delete_author(author_id)


# ---------------- categories ----------------

@router.post("/categories", response_model=Label, status_code=201,
             dependencies=[Depends(require_admin), Depends(require_csrf)])
def create_category(payload: CategoryInput, request: Request):
    return _catalog(request).create_category(payload.name)


@router.patch("/categories/{category_id}", response_model=Label,
              dependencies=[Depends(require_admin), Depends(require_csrf)])
def rename_category(payload: CategoryInput, request: Request, category_id: int = Path(gt=0)):
    return _catalog(request).rename_category(category_id, payload.name)


@router.delete("/categories/{category_id}", status_code=204,
               dependencies=[Depends(require_admin), Depends(require_csrf)])
def delete_category(request: Request, category_id: int = Path(gt=0)):
    _catalog(request).delete_category(category_id)


# ---------------- search sync jobs ----------------

@router.get("/admin/sync-jobs", response_model=SyncJobPage)
def list_sync_jobs(request: Request, user=Depends(require_admin),
                   state: str | None = Query(default=None, pattern="^(PENDING|RUNNING|DONE|FAILED)$"),
                   book_id: int | None = Query(default=None, gt=0),
                   page: int = Query(default=1, ge=1),
                   page_size: int = Query(default=20, ge=1, le=100)):
    return _catalog(request).list_sync_jobs(state=state, book_id=book_id, page=page, page_size=page_size)


@router.get("/admin/sync/status", response_model=SyncStatusView)
def sync_status(request: Request, user=Depends(require_admin)):
    return _catalog(request).sync_status()


@router.post("/admin/sync-jobs/{job_id}/retry", response_model=SyncRetryView,
             dependencies=[Depends(require_admin), Depends(require_csrf)])
def retry_sync_job(request: Request, job_id: int = Path(gt=0)):
    return _catalog(request).retry_sync_job(job_id)


@router.post("/admin/sync/rebuild", response_model=SyncRebuildView,
             dependencies=[Depends(require_admin), Depends(require_csrf)])
def rebuild_sync_jobs(request: Request):
    return _catalog(request).rebuild_sync_jobs()

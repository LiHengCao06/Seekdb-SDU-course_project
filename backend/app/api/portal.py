"""Reader-facing HTTP bridges. Replace services, keep URLs and DTOs stable."""
from fastapi import APIRouter, Depends, Path, Query, Request

from ..core.errors import ApiError
from ..schemas import BookPage, BookView, BorrowInput, Label, LoanPage, LoanView, SearchInput, SearchView
from ..security.dependencies import current_user, require_csrf, require_reader

router = APIRouter(prefix="/api", tags=["reader integration"])


@router.get("/books", response_model=BookPage)
def books(request: Request, user=Depends(current_user), q: str = Query(default="", max_length=200),
          category_id: int | None = Query(default=None, gt=0), author_id: int | None = Query(default=None, gt=0),
          available_only: bool = False, page: int = Query(default=1, ge=1),
          page_size: int = Query(default=12, ge=1, le=100)):
    return request.app.state.integrations.catalog.list_books(q=q, category_id=category_id,
        author_id=author_id, available_only=available_only, page=page, page_size=page_size)


@router.get("/books/{book_id}", response_model=BookView)
def book(request: Request, book_id: int = Path(gt=0), user=Depends(current_user)):
    return request.app.state.integrations.catalog.get_book(book_id)


@router.get("/categories", response_model=list[Label])
def categories(request: Request, user=Depends(current_user)):
    return request.app.state.integrations.catalog.categories()


@router.get("/loans/mine", response_model=LoanPage)
def my_loans(request: Request, user=Depends(require_reader), page: int = Query(default=1, ge=1),
             page_size: int = Query(default=20, ge=1, le=100)):
    if "reader_id" in request.query_params:
        raise ApiError(403, "FORBIDDEN", "本人记录接口不接受指定其他读者")
    return request.app.state.integrations.loans.list_mine(user["id"], page=page, page_size=page_size)


@router.post("/loans", response_model=LoanView, status_code=201, dependencies=[Depends(require_csrf)])
def borrow(payload: BorrowInput, request: Request, user=Depends(current_user)):
    reader_id = payload.reader_id or user["id"]
    if user["role"] != "ADMIN" and reader_id != user["id"]:
        raise ApiError(403, "FORBIDDEN", "不能为其他读者借书")
    reader = request.app.state.identities.user_by_id(reader_id)
    if not reader or reader["role"] != "READER":
        raise ApiError(404, "READER_NOT_FOUND", "目标读者不存在")
    return request.app.state.integrations.loans.borrow(user, reader, payload.book_id, payload.request_id)


@router.post("/loans/{loan_id}/return", response_model=LoanView, dependencies=[Depends(require_csrf)])
def return_book(request: Request, loan_id: int = Path(gt=0), user=Depends(current_user)):
    return request.app.state.integrations.loans.return_book(user, loan_id)


@router.post("/loans/{loan_id}/renew", response_model=LoanView, dependencies=[Depends(require_csrf)])
def renew(request: Request, loan_id: int = Path(gt=0), user=Depends(current_user)):
    return request.app.state.integrations.loans.renew(user, loan_id)


@router.post("/search/semantic", response_model=SearchView, dependencies=[Depends(require_csrf)])
def semantic_search(payload: SearchInput, request: Request, user=Depends(current_user)):
    return request.app.state.integrations.search.query(user, payload)

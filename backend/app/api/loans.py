from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from ..repositories.loans import list_loans
from ..schemas import LoanPage, LoanView
from ..security.dependencies import require_admin

router = APIRouter(prefix="/api/admin", tags=["loan administration"],
                   dependencies=[Depends(require_admin)])


class AdminLoanView(LoanView):
    reader_name: str
    operator_id: int
    overdue: bool
    resolution_note: str | None


class AdminLoanPage(LoanPage):
    items: list[AdminLoanView]


@router.get("/loans", response_model=AdminLoanPage)
def admin_loans(request: Request, page: int = Query(default=1, ge=1, le=1_000_000),
                page_size: int = Query(default=20, ge=1, le=100),
                reader_id: int | None = Query(default=None, gt=0, le=9223372036854775807),
                state: Literal["ACTIVE", "RETURNED", "LOST", "DAMAGED"] | None = None,
                overdue_only: bool = False):
    return list_loans(request.app.state.database, page=page, page_size=page_size,
                      reader_id=reader_id, state=state, overdue_only=overdue_only)

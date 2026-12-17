from typing import Literal

from fastapi import APIRouter, Depends, Query, Request

from ..repositories.loans import list_loans
from ..schemas import LoanPage, LoanView
from ..security.dependencies import require_admin, require_csrf
from ..schemas import Input
from pydantic import Field
from ..core.errors import ApiError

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


class Resolution(Input):
    state: Literal["LOST", "DAMAGED"]
    resolution_note: str = Field(min_length=1, max_length=500)


@router.post("/loans/{loan_id}/resolve", response_model=LoanView, dependencies=[Depends(require_csrf)])
def resolve(request: Request, loan_id: int, payload: Resolution, actor=Depends(require_admin)):
    service = request.app.state.integrations.loans
    if not hasattr(type(service), "resolve"):
        raise ApiError(503, "MODULE_NOT_CONNECTED", "异常处理服务未接入")
    return service.resolve(actor, loan_id, payload.state, payload.resolution_note)

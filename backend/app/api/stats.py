from fastapi import APIRouter, Depends, Query, Request

from ..security.dependencies import require_admin
from ..services.stats import summary

router = APIRouter(prefix="/api/admin", tags=["loan statistics"],
                   dependencies=[Depends(require_admin)])


@router.get("/stats/loans")
def loan_stats(request: Request, limit: int = Query(default=10, ge=1, le=100)):
    return summary(request.app.state.database, limit=limit)

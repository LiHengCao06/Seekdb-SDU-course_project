from fastapi import APIRouter, Depends, Path, Query, Request

from ..schemas import ReaderCreate, ReaderPage, ReaderPatch, ReaderView
from ..security.dependencies import require_admin, require_csrf

router = APIRouter(prefix="/api/readers", tags=["readers"], dependencies=[Depends(require_admin)])


@router.get("", response_model=ReaderPage)
def list_readers(request: Request, q: str = Query(default="", max_length=80),
                 page: int = Query(default=1, ge=1), page_size: int = Query(default=20, ge=1, le=100)):
    return request.app.state.identities.readers(q, page, page_size)


@router.post("", response_model=ReaderView, status_code=201, dependencies=[Depends(require_csrf)])
def create_reader(payload: ReaderCreate, request: Request):
    values = payload.model_dump(exclude={"password"})
    return request.app.state.identities.create_user(
        **values, password=payload.password.get_secret_value())


@router.patch("/{reader_id}", response_model=ReaderView, dependencies=[Depends(require_csrf)])
def patch_reader(payload: ReaderPatch, request: Request, reader_id: int = Path(gt=0)):
    return request.app.state.identities.patch_reader(reader_id, payload.model_dump(exclude_unset=True))

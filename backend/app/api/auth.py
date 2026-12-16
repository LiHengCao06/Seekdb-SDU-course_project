from fastapi import APIRouter, Depends, Request, Response

from ..core.errors import ApiError
from ..schemas import LoginInput, SessionView
from ..security.dependencies import check_origin, current_session, require_csrf

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=SessionView)
def login(payload: LoginInput, request: Request, response: Response):
    check_origin(request)
    settings = request.app.state.settings
    key = ((request.client.host if request.client else "local"), payload.username.lower())
    limiter = request.app.state.login_limiter
    limiter.check(key)
    try:
        token, result = request.app.state.identities.login(
            payload.username, payload.password.get_secret_value(), settings.session_hours)
    except ApiError as exc:
        if exc.code == "INVALID_CREDENTIALS":
            limiter.failed(key)
        raise
    limiter.clear(key)
    # Logging in rotates any prior browser session rather than leaving it active.
    old = request.cookies.get(settings.cookie_name)
    if old:
        request.app.state.identities.logout(old)
    response.set_cookie(settings.cookie_name, token, httponly=True, secure=settings.cookie_secure,
                        samesite="strict", max_age=settings.session_hours*3600, path="/")
    return result


@router.get("/me", response_model=SessionView)
def me(session=Depends(current_session)):
    return session


@router.post("/logout", status_code=204, dependencies=[Depends(require_csrf)])
def logout(request: Request, response: Response):
    settings = request.app.state.settings
    request.app.state.identities.logout(request.cookies[settings.cookie_name])
    response.delete_cookie(settings.cookie_name, path="/", secure=settings.cookie_secure,
                           httponly=True, samesite="strict")

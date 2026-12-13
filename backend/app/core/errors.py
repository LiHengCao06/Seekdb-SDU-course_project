from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def error_response(request: Request, status: int, code: str, message: str):
    return JSONResponse(status_code=status, content={"error": {
        "code": code, "message": message, "request_id": request.state.request_id,
    }})


async def api_error_handler(request: Request, exc: ApiError):
    return error_response(request, exc.status, exc.code, exc.message)


async def validation_error_handler(request: Request, exc: RequestValidationError):
    # Never echo Pydantic's input payload (it can contain passwords).
    return error_response(request, 422, "INVALID_INPUT", "输入不符合要求，请检查字段、格式和取值范围")

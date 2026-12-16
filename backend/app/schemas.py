from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

PositiveId = Annotated[int, Field(strict=True, gt=0)]


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class HealthView(BaseModel):
    status: Literal["ok"]
    version: str


class SystemView(BaseModel):
    identity_storage: Literal["seekdb-sql"]
    components: dict[str, Literal["demo", "connected", "unavailable"]]
    demo: bool
    contract_version: str


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginInput(Input):
    username: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: SecretStr = Field(min_length=1, max_length=128)


class ReaderCreate(Input):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: SecretStr = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)
    eligible: bool = Field(default=True, strict=True)
    max_loans: int = Field(default=5, strict=True, ge=1, le=50)
    loan_days: int = Field(default=30, strict=True, ge=1, le=180)


class ReaderPatch(Input):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    eligible: bool | None = Field(default=None, strict=True)
    enabled: bool | None = Field(default=None, strict=True)
    max_loans: int | None = Field(default=None, strict=True, ge=1, le=50)
    loan_days: int | None = Field(default=None, strict=True, ge=1, le=180)

    @field_validator("display_name", "eligible", "enabled", "max_loans", "loan_days")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("Explicit null is not supported")
        return value


class UserView(BaseModel):
    id: int
    username: str
    display_name: str
    role: Literal["ADMIN", "READER"]
    enabled: bool


class SessionView(BaseModel):
    user: UserView
    csrf_token: str


class ReaderView(UserView):
    eligible: bool
    max_loans: int
    loan_days: int


class Label(BaseModel):
    id: int
    name: str


class BookView(BaseModel):
    id: int
    isbn: str | None
    title: str
    summary: str
    category: Label
    authors: list[Label]
    total_copies: int = Field(ge=0)
    available_copies: int = Field(ge=0)
    status: Literal["ACTIVE", "INACTIVE"]


class LoanView(BaseModel):
    id: int
    reader_id: int
    book: BookView
    state: Literal["ACTIVE", "RETURNED", "LOST", "DAMAGED"]
    borrowed_at: datetime
    due_at: datetime
    closed_at: datetime | None
    renew_count: int


class BorrowInput(Input):
    book_id: PositiveId
    request_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    reader_id: PositiveId | None = None


class SearchInput(Input):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=5, strict=True, ge=1, le=20)
    category_id: PositiveId | None = None
    available_only: bool = False


class SearchItem(BaseModel):
    book: BookView
    distance: float


class SearchView(BaseModel):
    items: list[SearchItem]
    query: str


class BookPage(BaseModel):
    items: list[BookView]
    total: int
    page: int
    page_size: int


class LoanPage(BaseModel):
    items: list[LoanView]
    total: int
    page: int
    page_size: int


class ReaderPage(BaseModel):
    items: list[ReaderView]
    total: int
    page: int
    page_size: int

from fastapi import APIRouter, HTTPException, Request
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, EmailStr, Field, SecretStr, field_validator

from .. import repositories
from ..db import connect
from ..dependencies.auth import unauthorized
from ..services.auth import DUMMY_HASH, MAX_PASSWORD_BYTES, hash_password, issue_token, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])


class Login(BaseModel):
    # Preserve login compatibility with the team's seeded demo account.
    email: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def reject_nul(cls, email: str) -> str:
        if "\x00" in email:
            raise ValueError("Email contains a null character")
        return email


class Registration(Login):
    email: EmailStr
    password: SecretStr = Field(min_length=8, max_length=MAX_PASSWORD_BYTES)

    @field_validator("password")
    @classmethod
    def check_password_bytes(cls, password: SecretStr) -> SecretStr:
        if len(password.get_secret_value().encode()) > MAX_PASSWORD_BYTES:
            raise ValueError("Password exceeds 72 UTF-8 bytes")
        return password


class RegisteredUser(BaseModel):
    id: int
    email: str


class AccessToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/register", status_code=201, responses={409: {"description": "Account already exists"}})
def register(data: Registration) -> RegisteredUser:
    password_hash = hash_password(data.password.get_secret_value())
    try:
        with connect() as db:
            user = repositories.create_user(db, data.email, password_hash)
    except UniqueViolation:
        raise HTTPException(409, "Account already exists") from None
    return RegisteredUser(id=user.id, email=user.email)


@router.post("/login", responses={401: {"description": "Invalid credentials"}})
def login(data: Login, request: Request) -> AccessToken:
    with connect() as db:
        user = repositories.get_user_by_email(db, data.email)
    encoded_hash = user.password_hash if user else DUMMY_HASH
    valid_password = verify_password(data.password.get_secret_value(), encoded_hash)
    if user is None or not valid_password:
        raise unauthorized()
    return AccessToken(access_token=issue_token(user.id, request.app.state.settings))

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, SecretStr, StringConstraints
from typing_extensions import Annotated


Username = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]
UserRole = Literal["admin", "viewer"]


class LoginRequest(BaseModel):
    username: Username
    password: SecretStr


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    role: UserRole
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int

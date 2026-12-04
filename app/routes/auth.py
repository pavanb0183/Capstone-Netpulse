from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.config import JWT_ACCESS_TOKEN_SECONDS
from app.db.database import get_session
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, verify_password, verify_unknown_user_password


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(credentials: LoginRequest, session: Session = Depends(get_session, scope="function")):
    user = session.scalar(select(UserRow).where(UserRow.username == credentials.username))
    password = credentials.password.get_secret_value()

    if user is None:
        verify_unknown_user_password(password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    valid_password = verify_password(password, user.hashed_password)
    if not valid_password or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        expires_in=JWT_ACCESS_TOKEN_SECONDS,
    )


@router.get("/me", response_model=UserResponse)
def profile(user: UserRow = Depends(get_current_user)):
    return user

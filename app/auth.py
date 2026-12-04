from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.db.models import UserRow
from app.security import decode_access_token


bearer_scheme = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session, scope="function"),
) -> UserRow:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()

    try:
        subject = decode_access_token(credentials.credentials)
        user_id = int(subject)
        if user_id < 1:
            raise ValueError("Invalid subject")
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized() from None

    user = session.get(UserRow, user_id)
    if user is None or not user.is_active:
        raise unauthorized()
    return user


def require_admin(user: UserRow = Depends(get_current_user)) -> UserRow:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user

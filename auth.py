
import jwt

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import User, Role
from schemas import UserResponse
from security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_error = HTTPException(
        status_code=401,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = decode_access_token(token)
        user_id = int(payload["sub"])

        if not 0 < user_id <= 2147483647:
            raise ValueError

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise credentials_error

    result = db.execute(
        select(User, Role.name)
        .join(Role, User.role_id == Role.id)
        .where(User.id == user_id)
    ).one_or_none()

    if result is None:
        raise credentials_error

    user, role = result

    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=role
    )


def require_admin(
    user: UserResponse = Depends(get_current_user)
):
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return user

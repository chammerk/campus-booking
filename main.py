
import os
from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy import text, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from rooms import router as rooms_router
from fastapi.security import OAuth2PasswordRequestForm
from schemas import TokenResponse
from security import verify_password, create_access_token
from auth import get_current_user, require_admin
from bookings import router as bookings_router

from database import engine, get_db
from models import User, Role
from schemas import UserRegister, UserResponse
from security import hash_password

app = FastAPI(
    title="Campus Room Booking System",
    version="1.0.0"
)


@app.get("/")
def home():
    return {"message": "Campus Booking API is running"}


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "instance": os.getenv("INSTANCE_NAME", "local")
    }


@app.get("/db-check")
def database_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {"database": "connected"}

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


@app.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=201,
    tags=["Authentication"]
)
def register(
    data: UserRegister,
    db: Session = Depends(get_db)
):
    role = db.scalar(
        select(Role).where(Role.name == "user")
    )

    if role is None:
        raise HTTPException(
            status_code=500,
            detail="Default role not found"
        )

    email = str(data.email).lower()

    statement = (
        insert(User)
        .values(
            full_name=data.full_name,
            email=email,
            password_hash=hash_password(data.password),
            role_id=role.id
        )
        .on_conflict_do_nothing(
            index_elements=[User.email]
        )
        .returning(User.id)
    )

    user_id = db.scalar(statement)

    if user_id is None:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    db.commit()

    return {
        "id": user_id,
        "full_name": data.full_name,
        "email": email,
        "role": "user"
    }


@app.post(
    "/auth/login",
    response_model=TokenResponse,
    tags=["Authentication"]
)
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.scalar(
        select(User).where(
            User.email == form.username.strip().lower()
        )
    )

    if user is None or not verify_password(
        form.password, user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer"
    }


@app.get(
    "/auth/me",
    response_model=UserResponse,
    tags=["Authentication"]
)
def get_profile(
    user: UserResponse = Depends(get_current_user)
):
    return user


@app.get("/admin/check", tags=["Administration"])
def admin_check(
    user: UserResponse = Depends(require_admin)
):
    return {
        "message": "Admin access granted",
        "user": user.full_name
    }

app.include_router(rooms_router)

app.include_router(bookings_router)
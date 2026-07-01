"""
Authentication routes: registration and login (MongoDB-backed).
"""

from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pymongo.errors import DuplicateKeyError

from auth import create_access_token, hash_password, verify_password
from database import users_collection
from schemas import (
    RegisterResponse,
    TokenResponse,
    UserLogin,
    UserPublic,
    UserRegister,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(payload: UserRegister):
    """Create a new user account. Fails with 400 if the email already exists."""
    existing = await users_collection.find_one({"email": payload.email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists",
        )

    document = {
        "name": payload.name,
        "email": payload.email,
        "hashed_password": hash_password(payload.password),
        "created_at": datetime.utcnow(),
    }

    try:
        await users_collection.insert_one(document)
    except DuplicateKeyError:
        # Guards against a race between the find_one check and insert
        # (the unique index on email is the source of truth).
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email already exists",
        )

    return RegisterResponse(message="Account created successfully")


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin):
    """Authenticate a user and return a 24-hour JWT access token."""
    user = await users_collection.find_one({"email": payload.email})
    if not user or not verify_password(payload.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(subject=user["email"])

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserPublic(name=user["name"], email=user["email"]),
    )

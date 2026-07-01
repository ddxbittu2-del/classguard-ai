"""
Authentication utilities for ClassGuard AI.

Provides:
  - Password hashing/verification via passlib (bcrypt).
  - JWT creation and decoding via python-jose.
  - A `get_current_user` FastAPI dependency to protect routes.
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from database import users_collection
from models import user_helper

load_dotenv()

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
JWT_SECRET = os.getenv("JWT_SECRET", "change_me_in_production")
JWT_ALGORITHM = "HS256"
# Token lifetime: 24 hours.
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

# Password hashing context (bcrypt).
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Reads the bearer token from the "Authorization: Bearer <token>" header.
# tokenUrl points at the login route so Swagger UI's "Authorize" button works.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


# --------------------------------------------------------------------------- #
# Password helpers
# --------------------------------------------------------------------------- #
def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against its bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


# --------------------------------------------------------------------------- #
# JWT helpers
# --------------------------------------------------------------------------- #
def create_access_token(subject: str, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a signed JWT.

    The payload contains:
      - sub: the user's email.
      - exp: expiry timestamp.
    """
    expire = datetime.utcnow() + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode = {"sub": subject, "exp": expire}
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


# --------------------------------------------------------------------------- #
# Dependency: get the current authenticated user
# --------------------------------------------------------------------------- #
async def get_current_user(
    token: str = Depends(oauth2_scheme),
) -> Dict[str, Any]:
    """
    Decode the JWT, load the matching user from MongoDB, and return it.

    Returns the serialized user dict (with a string `id`). Raises 401 if the
    token is missing/invalid or the user no longer exists.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        email: Optional[str] = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = await users_collection.find_one({"email": email})
    if user is None:
        raise credentials_exception

    return user_helper(user)

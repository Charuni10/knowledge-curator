from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user, oauth2_scheme
from app.config.settings import settings
from app.core.jwt import create_access_token
from app.core.responses import ApiResponse
from app.core.token_blacklist import blacklist_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginResponse, RefreshRequest, TokenResponse
from app.schemas.user import LoginRequest, RegisterRequest, UserResponse
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest, db: AsyncSession = Depends(get_db)):
    user = await AuthService(db).register(request)
    return ApiResponse(success=True, message="User registered successfully", data=user)


@router.post("/login")
async def login(request: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await AuthService(db).login(request)
    return ApiResponse(success=True, message="Login successful", data=result)


@router.post("/refresh")
async def refresh_access_token(request: RefreshRequest):
    try:
        payload = jwt.decode(
            request.refresh_token, settings.secret_key, algorithms=[settings.algorithm]
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token"
        )

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

    user_id = payload.get("sub")
    email = payload.get("email")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    new_access_token = create_access_token({"sub": user_id, "email": email})
    return ApiResponse(
        success=True,
        message="Token refreshed",
        data=TokenResponse(access_token=new_access_token, refresh_token=request.refresh_token),
    )


@router.post("/logout")
async def logout(token: str = Depends(oauth2_scheme)):
    blacklist_token(token)
    return ApiResponse(success=True, message="Logged out successfully")


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return ApiResponse(
        success=True, message="OK", data=UserResponse.model_validate(current_user)
    )

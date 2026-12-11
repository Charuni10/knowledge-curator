from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_codes import ErrorCode
from app.core.exceptions import BadRequestException
from app.core.jwt import create_access_token, create_refresh_token
from app.core.password import hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginResponse, TokenResponse
from app.schemas.user import LoginRequest, RegisterRequest, UserResponse


class AuthService:
    def __init__(self, db: AsyncSession):
        self.repository = UserRepository(db)

    async def register(self, request: RegisterRequest) -> UserResponse:
        if await self.repository.exists_by_email(request.email):
            raise BadRequestException(
                message="Email already exists", error_code=ErrorCode.EMAIL_ALREADY_EXISTS
            )

        user = User(
            email=request.email,
            password_hash=hash_password(request.password),
            first_name=request.first_name,
            last_name=request.last_name,
            is_active=True,
            is_verified=False,
        )
        saved_user = await self.repository.create(user)
        return UserResponse.model_validate(saved_user)

    async def login(self, request: LoginRequest) -> LoginResponse:
        user = await self.repository.get_by_email(request.email)

        if user is None or not verify_password(request.password, user.password_hash):
            raise BadRequestException(
                message="Invalid email or password", error_code=ErrorCode.INVALID_CREDENTIALS
            )

        if not user.is_active:
            raise BadRequestException(
                message="Account is disabled", error_code=ErrorCode.ACCOUNT_DISABLED
            )

        access_payload = {"sub": str(user.id), "email": user.email}
        refresh_payload = {"sub": str(user.id), "email": user.email}

        return LoginResponse(
            user=UserResponse.model_validate(user),
            tokens=TokenResponse(
                access_token=create_access_token(access_payload),
                refresh_token=create_refresh_token(refresh_payload),
            ),
        )

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.auth import UserRegister, UserResponse
from app.services.auth_service import AuthService

from app.schemas.auth import UserLogin, TokenResponse
from app.api.dependencies import get_current_user
from app.models.user import User
from app.core.config import settings

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):

    auth_service = AuthService(db)

    try:
        user = auth_service.register_user(
            user_data.model_dump()
        )

        return user

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        )

@router.post("/login", response_model=TokenResponse)
def login(
    login_data: UserLogin,
    db: Session = Depends(get_db)
):

    auth_service = AuthService(db)

    try:
        token_data = auth_service.login_user(login_data)

        return {
            **token_data,
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }

    except ValueError as error:
        raise HTTPException(
            status_code=401,
            detail=str(error)
        )
@router.get("/me", response_model=UserResponse)
def get_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user
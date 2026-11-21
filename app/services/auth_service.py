from sqlalchemy.orm import Session

from app.repositories.user_repository import UserRepository
from app.core.security import hash_password
from app.core.security import verify_password, create_access_token

from app.schemas.auth import UserLogin


class AuthService:

    def __init__(self, db: Session):
        self.user_repository = UserRepository(db)

    def register_user(self, user_data: dict):

        email = user_data["email"].strip().lower()

        existing_user = self.user_repository.get_by_email(
            email
        )

        if existing_user:
            raise ValueError("Email already registered")

        hashed_password = hash_password(
            user_data["password"]
        )

        new_user_data = {
            "full_name": user_data["full_name"].strip(),
            "email": email,
            "hashed_password": hashed_password,
        }

        return self.user_repository.create(new_user_data)
    
    def login_user(self, login_data: UserLogin):

        email = str(login_data.email).strip().lower()

        user = self.user_repository.get_by_email(email)

        if not user:
            raise ValueError("Invalid email or password")

        if not verify_password(
            login_data.password,
            user.hashed_password
        ):
            raise ValueError("Invalid email or password")

        if not user.is_active:
            raise ValueError("Account is inactive")

        token = create_access_token(user.id)

        return {
            "access_token": token,
            "token_type": "bearer"
        }
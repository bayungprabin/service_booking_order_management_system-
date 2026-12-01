from getpass import getpass

from sqlalchemy import select

from app.db.session import get_session_factory
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.services.auth import create_user


def main() -> None:
    email = input("Admin email: ").strip()
    full_name = input("Admin full name: ").strip()
    password = getpass("Admin password (minimum 8 characters): ")
    confirmation = getpass("Confirm admin password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    credentials = RegisterRequest(
        email=email,
        full_name=full_name,
        password=password,
    )

    with get_session_factory()() as db:
        existing_admin = db.scalar(
            select(User.id).where(User.role == UserRole.ADMIN).limit(1)
        )
        if existing_admin is not None:
            raise SystemExit("An admin account already exists.")

        create_user(
            db,
            email=str(credentials.email),
            full_name=credentials.full_name,
            password=credentials.password,
            role=UserRole.ADMIN,
        )
    print(f"Created the first admin account for {credentials.email}.")


if __name__ == "__main__":
    main()

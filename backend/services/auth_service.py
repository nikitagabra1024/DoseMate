
from sqlalchemy.orm import Session
from pwdlib import PasswordHash

from models import User
from schemas import UserRegister


password_hash = PasswordHash.recommended()


def register_user(user_data: UserRegister, db: Session):

    # Check whether email already exists
    existing_email = db.query(User).filter(
        User.email == user_data.email
    ).first()

    if existing_email:
        return {
            "status": "error",
            "message": "Email already registered"
        }

    # Check whether phone number already exists
    if user_data.phone:
        existing_phone = db.query(User).filter(
            User.phone == user_data.phone
        ).first()

        if existing_phone:
            return {
                "status": "error",
                "message": "Phone number already registered"
            }

    # Hash the password
    hashed_password = password_hash.hash(user_data.password)

    # Create new user
    new_user = User(
        full_name=user_data.full_name,
        email=user_data.email,
        phone=user_data.phone,
        password_hash=hashed_password,
        account_type=user_data.account_type
    )

    # Save user in database
    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        return {
            "status": "success",
            "message": "User registered successfully",
            "user": {
                "user_id": new_user.user_id,
                "full_name": new_user.full_name,
                "email": new_user.email,
                "phone": new_user.phone,
                "account_type": new_user.account_type
            }
        }

    except Exception:
        db.rollback()
        raise

def login_user(user_data, db: Session):

    # Find user using email
    user = db.query(User).filter(
        User.email == user_data.email
    ).first()

    # Check whether user exists
    if not user:
        return {
            "status": "error",
            "message": "Invalid email or password"
        }

    # Verify entered password against stored hash
    if not password_hash.verify(
        user_data.password,
        user.password_hash
    ):
        return {
            "status": "error",
            "message": "Invalid email or password"
        }

    # Check whether account is active
    if not user.is_active:
        return {
            "status": "error",
            "message": "Your account is inactive"
        }

    # Return successful login response
    return {
        "status": "success",
        "message": "Login successful",
        "user": {
            "user_id": user.user_id,
            "full_name": user.full_name,
            "email": user.email,
            "account_type": user.account_type
        }
    }

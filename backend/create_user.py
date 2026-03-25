"""
Create an application user.

Usage (inside Docker or locally with .env):
    python create_user.py admin@example.com mypassword
"""
import sys
import os

os.environ.setdefault("JWT_SECRET", "dev-secret-change-in-production")

import bcrypt
from app.database import Base, engine, SessionLocal
from app import models


def create_user(email: str, password: str) -> None:
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        existing = db.query(models.User).filter(models.User.email == email).first()
        if existing:
            print(f"User '{email}' already exists.")
            return
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        user = models.User(email=email, hashed_password=hashed)
        db.add(user)
        db.commit()
        print(f"User '{email}' created successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python create_user.py <email> <password>")
        sys.exit(1)
    create_user(sys.argv[1], sys.argv[2])

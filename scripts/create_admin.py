"""
어드민 계정 생성 스크립트.
Usage: python scripts/create_admin.py <username> <password>
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.core.security import hash_password

Base.metadata.create_all(bind=engine)


def create_admin(username: str, password: str) -> None:
    db = SessionLocal()
    try:
        if db.query(User).filter(User.username == username).first():
            print(f"[!] User '{username}' already exists.")
            return
        user = User(username=username, hashed_password=hash_password(password))
        db.add(user)
        db.commit()
        print(f"[+] Admin user '{username}' created successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python scripts/create_admin.py <username> <password>")
        sys.exit(1)
    create_admin(sys.argv[1], sys.argv[2])

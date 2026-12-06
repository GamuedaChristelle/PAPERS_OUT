
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from mysql.connector import IntegrityError

from database import get_db_connection
from auth import hash_password, verify_password, create_access_token
from dependencies import (
    get_current_user,
    require_student,
    require_operator
)
from rate_limiter import limiter


router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


class StudentRegistration(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: str = Field(min_length=5, max_length=100)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: str
    password: str


# STUDENT REGISTRATION

@router.post("/register", status_code=201)
@limiter.limit("5/minute")
def register(request: Request, data: StudentRegistration):

    username = data.username.strip()
    email = data.email.strip().lower()

    if len(username) < 3:
        raise HTTPException(
            status_code=400,
            detail="Invalid username."
        )

    if "@" not in email:
        raise HTTPException(
            status_code=400,
            detail="Invalid email address."
        )

    user_id = str(uuid4())
    password_hash = hash_password(data.password)

    connection = get_db_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO users (
                user_id,
                username,
                email,
                password_hash,
                role
            )
            VALUES (%s, %s, %s, %s, 'Student')
            """,
            (user_id, username, email, password_hash)
        )

        connection.commit()

        return {
            "message": "Student registered successfully!",
            "user_id": user_id,
            "username": username,
            "email": email,
            "role": "Student"
        }

    except IntegrityError:
        connection.rollback()

        raise HTTPException(
            status_code=409,
            detail="Username or email already exists."
        )

    finally:
        cursor.close()
        connection.close()


# USER LOGIN

@router.post("/login")
@limiter.limit("5/minute")
def login(request: Request, data: UserLogin):

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                user_id,
                username,
                email,
                password_hash,
                role
            FROM users
            WHERE email = %s
            """,
            (data.email.strip().lower(),)
        )

        user = cursor.fetchone()

        if not user or not verify_password(
            data.password,
            user["password_hash"]
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password."
            )

        access_token = create_access_token(
            user["user_id"],
            user["role"]
        )

        return {
            "message": "Login successful!",
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": user["user_id"],
            "username": user["username"],
            "role": user["role"]
        }

    finally:
        cursor.close()
        connection.close()


# CURRENT AUTHENTICATED USER

@router.get("/me")
def get_me(
    user: dict = Depends(get_current_user)
):
    return {
        "message": "Authentication successful!",
        "user_id": user["user_id"],
        "role": user["role"]
    }


# STUDENT ACCESS TEST

@router.get("/student-only")
def student_only(
    user: dict = Depends(require_student)
):
    return {
        "message": "Student access granted!",
        "role": user["role"]
    }


# OPERATOR ACCESS TEST

@router.get("/operator-only")
def operator_only(
    user: dict = Depends(require_operator)
):
    return {
        "message": "Operator access granted!",
        "role": user["role"]
    }

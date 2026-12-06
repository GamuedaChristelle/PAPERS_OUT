
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jwt.exceptions import InvalidTokenError
from auth import decode_access_token

security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    try:
        payload = decode_access_token(credentials.credentials)

        return {
            "user_id": payload["sub"],
            "role": payload["role"]
        }

    except InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token."
        )


def require_student(user: dict = Depends(get_current_user)):
    if user["role"] != "Student":
        raise HTTPException(
            status_code=403,
            detail="Student access only."
        )

    return user


def require_operator(user: dict = Depends(get_current_user)):
    if user["role"] != "Operator":
        raise HTTPException(
            status_code=403,
            detail="Operator access only."
        )

    return user

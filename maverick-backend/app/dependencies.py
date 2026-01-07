import base64
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import ExpiredSignatureError, jwt, JWTError
from qdrant_client.qdrant_client import QdrantClient
from supabase import create_client

from app.models.user import User
from .config import settings

security = HTTPBearer()

def get_qdrant_client():
    qdrant_client = QdrantClient(
        url=settings.QDRANT_URL,
        api_key=settings.QDRANT_API_KEY,
    )
    return qdrant_client

def get_supabase_client():
    supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
    return supabase

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), supabase = Depends(get_supabase_client)):
    try:
        jwt_token = credentials.credentials
        data = supabase.auth.get_user(jwt_token).dict()
        user_identity = data["user"]["identities"][0]["identity_data"]
        return User(
            user_id=user_identity["sub"],
            email=user_identity["email"]
        )
    except ExpiredSignatureError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as e:
        print(f"JWT Error details: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
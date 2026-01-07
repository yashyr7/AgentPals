from datetime import datetime
from pydantic import BaseModel
from typing import Optional

class User(BaseModel):
    user_id: str
    name: Optional[str]
    email: str

class UserCreate(BaseModel):
    name: str
    email: str

class UserResponse(BaseModel):
    user_id: str
    name: str
    email: str
    created_at: datetime
    updated_at: datetime
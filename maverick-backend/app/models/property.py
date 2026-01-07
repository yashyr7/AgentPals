from pydantic import BaseModel
from typing import Optional

class PropertyData(BaseModel):
    name: str
    address: str
    metadata: Optional[dict] = None
    documents: Optional[list] = []

class PropertyUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    metadata: Optional[dict] = None
    documents: Optional[list] = None

class PropertyCreate(BaseModel):
    message: str
    property_id: str

class PropertyResponse(BaseModel):
    property_id: str
    name: str
    address: Optional[str] = None
    metadata: Optional[dict] = None
    created_at: str
    updated_at: str
    
class DeletePropertyResponse(BaseModel):
    message: str
    property_id: str

class EditPropertyResponse(BaseModel):
    message: str
    property: PropertyResponse

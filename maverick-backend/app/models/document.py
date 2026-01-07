from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class DocumentMetadata(BaseModel):
    filename: str
    content_type: str
    size: int

class DocumentResponse(BaseModel):
    document_id: str
    document_name: str
    document_metadata: DocumentMetadata
    created_at: datetime
    updated_at: datetime
    indexing_status: str
    signed_url: str

class UploadDocumentResponse(BaseModel):
    document_id: str
    filename: str
    file_size: str
    created_at: datetime

class RenewedURLResponse(BaseModel):
    document_id: str
    signed_url: str

class GetDocumentsResponse(BaseModel):
    documents: List[DocumentResponse]

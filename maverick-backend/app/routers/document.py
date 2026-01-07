import json
from fastapi import APIRouter, BackgroundTasks, UploadFile, File, HTTPException, Depends
from datetime import datetime, timedelta
from typing import List
import uuid

from app.background_tasks.background_indexing import index_in_qdrant

from ..dependencies import get_current_user, get_supabase_client
from app.models.document import UploadDocumentResponse, GetDocumentsResponse, DocumentResponse

router = APIRouter()

class SignedURLCache:
    def __init__(self):
        self.cache = {}

    def get_signed_url(self, file_path, supabase, expires_in=3600):
        current_time = datetime.utcnow()

        # Check if we have a cached URL and if it's still valid
        if file_path in self.cache:
            url_info = self.cache[file_path]
            if current_time < url_info['expires_at']:
                return url_info['signed_url']

        # Generate a new signed URL
        signed_url_response = supabase.storage.from_("user_documents").create_signed_url(file_path, expires_in=expires_in)
        signed_url = signed_url_response.get('signedURL')

        # Cache the new signed URL and its expiration time
        self.cache[file_path] = {
            'signed_url': signed_url,
            'expires_at': current_time + timedelta(seconds=expires_in)
        }

        return signed_url

signed_url_cache = SignedURLCache()

@router.post("/documents/upload", response_model=List[UploadDocumentResponse])
async def upload_files(background_tasks: BackgroundTasks, property_id: str, files: List[UploadFile] = File(...), 
                       current_user: dict = Depends(get_current_user), 
                       supabase=Depends(get_supabase_client)):
    uploaded_files = []
    bucket_name = "user_documents"

    for file in files:
        try:
            # Ensure the file is a PDF
            if file.content_type != "application/pdf":
                raise HTTPException(status_code=400, detail="Only PDF files are allowed")

            # Generate document_id
            document_id = str(uuid.uuid4())
            # Define the file path in the format "property_id/document_id/filename"
            file_path = f"{property_id}/{document_id}/{file.filename}"
            file_data = await file.read()  # Read the file content as bytes
            # Upload file to Supabase storage with the defined file path and content type
            supabase.storage.from_(bucket_name).upload(
                file=file_data, path=file_path, file_options={"content-type": "application/pdf"}
            )
            
            file_size = len(file_data)
                
            # Prepare document metadata
            created_at = datetime.utcnow().isoformat()
            document_metadata = {
                "filename": file.filename,
                "content_type": "application/pdf",
                "size": len(file_data)
            }

            # Insert document into `documents` table
            document_data = {
                "document_id": document_id,
                "document_name": file.filename,
                "document_metadata": document_metadata,
                "created_at": created_at,
                "updated_at": created_at
            }
            supabase.table("documents").insert(document_data).execute()

            # Insert record into `property_documents` table
            property_document_data = {
                "document_id": document_id,
                "property_id": property_id,
                "created_at": created_at
            }
            supabase.table("property_documents").insert(property_document_data).execute()
            
            supabase.table("property_analysis").update({
                "status": "pending",
            }).eq("property_id", property_id).execute()
            
            now = datetime.utcnow().isoformat()
            analysis_data = {
                "property_id": property_id,
                "status": "upload_documents",
                "analysis_results": json.dumps({}),
                "overall_commentary": "",
                "created_at": now,
                "updated_at": now
            }
            
            supabase.table('property_analysis_v2').upsert(analysis_data).execute()
            
            background_tasks.add_task(index_in_qdrant, property_id, document_id, background_tasks)
            
            uploaded_files.append(UploadDocumentResponse(
                document_id=document_id,
                filename=file.filename,
                file_size=str(file_size),
                created_at=created_at
            ))
            
        except Exception as e:
            print(str(e))
            raise HTTPException(status_code=500, detail=str(e))
    
    return uploaded_files


@router.get("/documents/{property_id}", response_model=GetDocumentsResponse)
async def get_documents(property_id: str, 
                        current_user: dict = Depends(get_current_user),
                        supabase=Depends(get_supabase_client)):
    # Fetch documents related to the property
    response = supabase.table("property_documents").select("*").eq("property_id", property_id).execute()
    property_documents = response.data

    documents = []
    for prop_doc in property_documents:
        document_info = supabase.table("documents").select("*").eq("document_id", prop_doc["document_id"]).single().execute()        
        document_data = document_info.data

        # Generate the file path for the document
        file_path = f"{property_id}/{document_data['document_id']}/{document_data['document_name']}"

        # Retrieve the signed URL using the caching mechanism
        signed_url = signed_url_cache.get_signed_url(file_path, supabase, expires_in=3600)

        # Append the document information including the signed URL to the list
        documents.append(DocumentResponse(
            document_id=document_data['document_id'],
            document_name=document_data['document_name'],
            document_metadata=document_data['document_metadata'],
            created_at=document_data['created_at'],
            updated_at=document_data['updated_at'],
            indexing_status="IN_PROGRESS",
            signed_url=signed_url
        ))
    
    return GetDocumentsResponse(documents=documents)

@router.get("/documents/{property_id}/{document_id}", response_model=DocumentResponse)
async def get_document_by_id(property_id: str, 
                             document_id: str, 
                             current_user: dict = Depends(get_current_user),
                             supabase=Depends(get_supabase_client)):
    # Fetch the document related to the property and document_id
    document_info = supabase.table("documents").select("*").eq("document_id", document_id).single().execute()
    
    if not document_info.data:
        raise HTTPException(status_code=404, detail="Document not found")

    document_data = document_info.data

    # Generate the file path for the document
    file_path = f"{property_id}/{document_data['document_id']}/{document_data['document_name']}"

    # Retrieve the signed URL using the caching mechanism
    signed_url = signed_url_cache.get_signed_url(file_path, supabase, expires_in=3600)

    # Return the document information including the signed URL
    return DocumentResponse(
        document_id=document_data['document_id'],
        document_name=document_data['document_name'],
        document_metadata=document_data['document_metadata'],
        created_at=document_data['created_at'],
        updated_at=document_data['updated_at'],
        indexing_status="IN_PROGRESS",
        signed_url=signed_url
    )
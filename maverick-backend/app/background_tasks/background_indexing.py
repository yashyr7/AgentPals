import io
import re
import tempfile
from fastapi import HTTPException, BackgroundTasks, Depends
from langchain_qdrant.vectorstores import Qdrant
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client.models import PointStruct, VectorParams, Distance
from langchain_community.document_loaders import UnstructuredMarkdownLoader
from qdrant_client.qdrant_client import QdrantClient

from app.background_tasks.background_analysis import start_analysis_task
from app.dependencies import get_qdrant_client, get_supabase_client
from .common import embeddings, COLLECTION_NAME, parser


def extract_page_numbers(text):
    # Regex pattern to find 'Page [number]' in the text
    page_pattern = re.compile(r'Page\s+(\d+)', re.IGNORECASE)
    matches = page_pattern.findall(text)
    if matches:
        return matches[-1]  # Returns the last found page number, assuming text is in sequence
    return None

async def index_in_qdrant(
    property_id: str,
    document_id: str,
    background_tasks: BackgroundTasks
):
    qdrant_client = get_qdrant_client()
    qdrant = Qdrant(qdrant_client, COLLECTION_NAME, embeddings, metadata_payload_key="metadata")
    supabase = get_supabase_client()
    # Fetch document metadata from the database
    document = supabase.table("documents").select("*").eq("document_id", document_id).single().execute()

    # Download the document from Supabase storage (handle in-memory)
    bucket_name = f"user_documents"
    document_name = document.data['document_name']
    file_path = f"{property_id}/{document_id}/{document_name}"
    download_response = supabase.storage.from_(bucket_name).download(file_path)

    try:
        with tempfile.TemporaryDirectory() as temp_folder:
            local_file_path = f"{temp_folder}/{document_name}"
            
            # Save the downloaded file locally
            with open(local_file_path, "wb") as buffer:
                buffer.write(download_response)

            # Parse the document using LlamaParse
            llama_parse_documents = parser.load_data(local_file_path)
            print(f"Document {document_name} parsing completed by LLAMA Parser")

            # Create markdown output
            markdown_path = f"{local_file_path}_output.md"
            with open(markdown_path, 'w', encoding='utf8') as f:
                for doc in llama_parse_documents:
                    f.write(doc.text + '\n')

            # Load the markdown file
            loader = UnstructuredMarkdownLoader(markdown_path)
            documents = loader.load()

            # Split the document into chunks using text_splitter
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=100)
            docs = text_splitter.split_documents(documents)

            print(f"length of documents loaded: {len(documents)}")
            print(f"total number of document chunks generated : {len(docs)}")
            # Prepare the points with metadata for Qdrant
            for doc in docs:
                doc.metadata['property_id'] = property_id
                doc.metadata['document_id'] = document_id
                doc.metadata['source'] = document_name
                page_number = extract_page_numbers(doc.page_content)
                if page_number:
                    doc.metadata['page_number'] = page_number
                else:
                    doc.metadata['page_number'] = 'N/A'
            qdrant.add_documents(docs)

            # Update indexing status to 'INDEXED'
            supabase.table("documents").update({"indexing_status": "INDEXED"}).eq("document_id", document_id).execute()
            
            # Check and trigger analysis if all documents are indexed
            await check_and_trigger_analysis(property_id, background_tasks=background_tasks)

    except Exception as e:
        print(str(e))
        supabase.table("documents").update({"indexing_status": "FAILED"}).eq("document_id", document_id).execute()
        raise HTTPException(status_code=500, detail=str(e))


async def check_and_trigger_analysis(property_id: str, background_tasks: BackgroundTasks):
    supabase = get_supabase_client()
    
    # Step 1: Fetch all property_documents related to the property_id
    property_documents_result = supabase.table("property_documents")\
        .select("document_id")\
        .eq("property_id", property_id).execute()
    
    document_ids = [doc['document_id'] for doc in property_documents_result.data]

    if not document_ids:
        raise Exception("No documents found for the given property_id.")

    # Step 2: Fetch all documents with the retrieved document_ids
    documents_result = supabase.table("documents")\
        .select("indexing_status")\
        .in_("document_id", document_ids)\
        .execute()

    if all(doc['indexing_status'] == "INDEXED" for doc in documents_result.data):
        # Trigger analysis task in the background
        background_tasks.add_task(start_analysis_task, property_id)
        print(f"Triggering analysis for property {property_id}")
    else:
        print(f"Not all documents are indexed yet for property {property_id}")
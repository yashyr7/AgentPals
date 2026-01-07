import asyncio
import os
from dotenv import load_dotenv
from qdrant_client.http import models
from app.background_tasks.background_analysisV2 import start_analysis_task_v2
from app.background_tasks.background_indexing import index_in_qdrant, check_and_trigger_analysis
from app.dependencies import get_qdrant_client, get_supabase_client
from fastapi import BackgroundTasks

# Load environment variables
load_dotenv()

import nest_asyncio
nest_asyncio.apply()

# Use actual document_id and property_id
DOCUMENT_ID = "7ba2bcb6-814f-424f-b801-44a91d9acc80"
PROPERTY_ID = "755859a9-f3a3-4314-a780-38ee4cf59377"

def inspect_collection(collection_name: str):
    qdrant = get_qdrant_client()# Adjust this URL based on your Qdrant setup
    response = qdrant.scroll(collection_name=collection_name, limit=10)
    
    print("Documents in collection:")
    for point in response:
        print(point)


async def test_real_indexing_and_analysis():
    # Get actual Supabase and Qdrant clients
    supabase = get_supabase_client()
    qdrant = get_qdrant_client()
    
    # Step 1: Index the document (if necessary)
    # Uncomment these lines if you need to perform the indexing step as part of the test
    # print(f"Indexing document {DOCUMENT_ID} for property {PROPERTY_ID}")
    # await index_in_qdrant(PROPERTY_ID, DOCUMENT_ID, background_tasks=background_tasks)

    # Check if indexing was successful
    # document = supabase.table("documents").select("indexing_status").eq("document_id", DOCUMENT_ID).single().execute()
    # assert document.data['indexing_status'] == "INDEXED", "Document indexing failed"

    # Step 2: Trigger analysis
    await start_analysis_task_v2("1c3ae774-d8db-405b-a941-a054e99cfbb7")
    #inspect_collection("property_documents")

if __name__ == "__main__":
    asyncio.run(test_real_indexing_and_analysis())

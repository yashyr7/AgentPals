from langchain_cohere import CohereEmbeddings
from llama_parse import LlamaParse
from ..config import settings

# Common collection name
COLLECTION_NAME = "property_documents"

# Initialize embeddings
embeddings = CohereEmbeddings(model="embed-english-light-v3.0",cohere_api_key=settings.COHERE_API_KEY)

# Initialize LLAMA parser (PDF parsing)
parser = LlamaParse(
    api_key=settings.LLAMA_CLOUD_API_KEY,
    result_type="markdown",
    verbose=True,
    language="en",
)

import nest_asyncio; nest_asyncio.apply()
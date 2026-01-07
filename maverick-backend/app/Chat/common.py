import cohere
from fastapi import  WebSocket
from typing import List, Dict
from langchain.chains import RetrievalQA
from langchain_cohere import CohereEmbeddings
from langchain.chains import StuffDocumentsChain, LLMChain
from langchain_cohere import ChatCohere
from langchain.prompts import ChatPromptTemplate
from langchain.callbacks.streaming_stdout import StreamingStdOutCallbackHandler
from langchain_core.output_parsers import StrOutputParser
from langchain_qdrant.vectorstores import Qdrant
from app.dependencies import  get_qdrant_client
from ..config import settings


# Common collection name
COLLECTION_NAME = "property_documents"

# Initialize embeddings
embeddings = CohereEmbeddings(model="embed-english-light-v3.0",cohere_api_key=settings.COHERE_API_KEY)

# Define templates and house components
GENERIC_TEMPLATE = """You are a friendly and helpful AI assistant for a property management system. Your role is to assist users with property-related queries and engage in general conversation. 

If provided, use the following context to answer property-related questions:
{context}

Remember previous interactions in this conversation if available.

User's message: {question}

Instructions:
If the user's message is a greeting or general conversation (like "Hello", "How are you?", etc.), respond in a friendly manner and ask how you can help with any property-related questions.
If the user asks a property-related question, use the provided context (if any) to give an informed answer.
If the user's question isn't strictly property-related but you can still help, provide a helpful response.
If you don't have enough information to answer a specific question, politely say so and ask if there's anything else you can help with.
Always maintain a helpful and professional tone.

Please provide your response:
"""

# To Store active connections in memory 
active_connections = {}

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, property_id: str):
        await websocket.accept()
        if property_id not in self.active_connections:
            self.active_connections[property_id] = []
        self.active_connections[property_id].append(websocket)

    def disconnect(self, websocket: WebSocket, property_id: str):
        if property_id in self.active_connections:
            self.active_connections[property_id].remove(websocket)
            if not self.active_connections[property_id]:
                del self.active_connections[property_id]

    async def send_message(self, message: str, property_id: str):
        if property_id in self.active_connections:
            for connection in self.active_connections[property_id]:
                await connection.send_text(message)
    
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

# Initializing ConnectionManager
manager = ConnectionManager()

def get_cohere_client():
    """Initialize and return a Cohere client."""
    return cohere.Client(settings.COHERE_API_KEY)

def get_retriever(property_id: str):
    """
    Initialize and return a Qdrant retriever for the given property_id.
    """
    qdrant_client = get_qdrant_client()
    vector_store = Qdrant(
        client=qdrant_client,
        collection_name=COLLECTION_NAME,
        embeddings=embeddings,
        metadata_payload_key="metadata"
    )
    retriever = vector_store.as_retriever(
        search_kwargs={"filter": {'property_id': property_id}}
    )
    return retriever

def get_chain(retriever, template=GENERIC_TEMPLATE):
    prompt = ChatPromptTemplate.from_template(template)
    return prompt, retriever
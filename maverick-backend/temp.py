#!/usr/bin/env python
import os

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from fastapi import FastAPI, File, UploadFile, HTTPException, Depends
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_cohere import ChatCohere
from langchain_community.vectorstores import Qdrant
from langchain_community.document_loaders import UnstructuredMarkdownLoader
from qdrant_client import QdrantClient
from langchain_cohere import CohereEmbeddings
from langchain_core.pydantic_v1 import BaseModel
import shutil
from fastapi import Response  # Import Query for optional query parameters
import secrets
import nltk
nltk.download('all')
from llama_parse import LlamaParse
import nest_asyncio
import os

nest_asyncio.apply()

# Load environment variables
COHERE_API_KEY = os.getenv("COHERE_API_KEY")
QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY")

# Global variable to track if the document has been uploaded and processed
document_processed = False

# Initialize FastAPI app
app = FastAPI(
    title="LangChain Server",
    version="1.0",
    description="A simple API server using Langchain's Runnable interfaces",
)

# Set CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Initialize embeddings
embeddings = CohereEmbeddings(model="embed-english-light-v3.0")

# Initialize Qdrant client (Vector DB)
COLLECTION_NAME = "my_documents"
global QDRANT_CLIENT
client = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
)
QDRANT_CLIENT = Qdrant(client, COLLECTION_NAME, embeddings, metadata_payload_key="metadata")

# Initialize LLAMA parser (PDF parsing)
parser = LlamaParse(
    api_key=LLAMA_CLOUD_API_KEY,
    result_type="markdown"
)

def get_retriever(group_id: str):
  return QDRANT_CLIENT.as_retriever(
      search_kwargs={'filter': {
          'group_id': group_id
      }})

  # Dependency for chat chain


from langchain.chains import RetrievalQA
from langchain.chains import StuffDocumentsChain, LLMChain


def get_chain(retriever=Depends(get_retriever)):
  template = """Answer the question based only on the following context:
    {context}
    Question: {question}
    """
  prompt = ChatPromptTemplate.from_template(template)
  model = ChatCohere(api_key=COHERE_API_KEY)
  output_parser = StrOutputParser()

  # Create the LLMChain
  llm_chain = LLMChain(llm=model, prompt=prompt, output_parser=output_parser)

  # Create the StuffDocumentsChain
  stuff_documents_chain = StuffDocumentsChain(llm_chain=llm_chain,
                                              document_variable_name="context")

  # Create the RetrievalQA chain
  chain = RetrievalQA(combine_documents_chain=stuff_documents_chain,
                      retriever=retriever)

  return chain


# Models
class Question(BaseModel):
  __root__: str


def generate_group_id():
  return secrets.token_urlsafe(8)


# Routes
@app.post("/upload", status_code=200)
async def upload_document(response: Response, file: UploadFile = File(...)):
  group_id = generate_group_id()
  # response.set_cookie(key="group_id", value=group_id, httponly=True)
  global document_processed
  # Save the uploaded file to disk
  with open(file.filename, "wb") as buffer:
    shutil.copyfileobj(file.file, buffer)

  llama_parse_documents = parser.load_data(file.filename)
  print("Document parsing completed by LLAMA Parser")

  temp_folder="data/" + group_id
  os.mkdir(temp_folder)
  markdown_path = temp_folder + "/output.md"
  with open(markdown_path, 'a', encoding='utf8') as f:  # Open the file in append mode ('a')
      for doc in llama_parse_documents:
          f.write(doc.text + '\n')

  loader = UnstructuredMarkdownLoader(markdown_path)
  documents = loader.load()
  # Split loaded documents into chunks
  text_splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=100)
  docs = text_splitter.split_documents(documents)

  print(f"length of documents loaded: {len(documents)}")
  print(f"total number of document chunks generated :{len(docs)}")

  # Add group_id to each document's payload
  for doc in docs:
    doc.metadata['group_id'] = group_id
    QDRANT_CLIENT.add_documents(docs)

  document_processed = True
  cleanup_temp_data(file.filename, temp_folder)
  return {"filename": file.filename, "group_id": group_id}

def cleanup_temp_data(filename, temp_folder):
    print("Deleting file {} and folder {}".format(filename, temp_folder))
    if os.path.exists(filename):
        os.remove(filename)
        print("Deleted temp file {}".format(filename))
    else:
        print("The file {} does not exist".format(filename))

    shutil.rmtree(temp_folder)
    print("The folder {} and its contents have been deleted.".format(temp_folder))

class ChatResponse(BaseModel):
  response: str



@app.post("/rag", response_model=ChatResponse)
async def rag_endpoint(question: Question, group_id: str):
  if group_id is None:
    raise HTTPException(status_code=403,
                        detail="Please upload a document first.")

  retriever = get_retriever(group_id)
  chain = get_chain(retriever)

  # Print the retrieved context
  retrieved_docs = chain.retriever.get_relevant_documents(question.__root__)
  print("Retrieved Documents:")
  for doc in retrieved_docs:
    print(doc.page_content)

  # # Combine the retrieved documents into a single string
  # combined_docs = chain.combine_documents_chain.run(
  #     input_documents=retrieved_docs, question=question.__root__)
  # print("Combined Documents:")
  # print(combined_docs)

  # # Get the context used for generating the response
  # context_used = chain.combine_documents_chain.input_documents
  # print("Context used for generating the response:")
  # for doc in context_used:
  #   print(doc.page_content)

  result = chain.invoke(question.__root__)

  return {"response": result['result']}


@app.get("/")
async def redirect_root_to_docs():
  return RedirectResponse("/docs")


# Run the server
if __name__ == "__main__":
  import uvicorn
  uvicorn.run(app, host="0.0.0.0", port=8000, loop='asyncio')
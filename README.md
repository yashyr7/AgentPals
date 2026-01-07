# A Simple Full Stack RAG-bot for Enterprises using React, Qdrant, Langchain, Cohere and FastAPI

## Maverick Frontend

This React-based frontend application provides a user interface for an AI-powered document chat system, allowing users to interact with their uploaded documents through natural language queries.

This React-based frontend application provides a user interface for an AI-powered document chat system, allowing users to interact with their uploaded documents through natural language queries.

## Features

- **Interactive Chat Interface**: Users can chat with the uploaded document to get context-aware answers.
- **Document Upload**: Supports uploading of PDF documents to be processed and queried.
- **Real-time Processing Indicator**: Shows a spinner during document upload and processing to enhance user experience.
- **Error Handling**: Displays error messages if the server encounters any issues.

## How to Use

1. **Set Up Your Environment**:
   - Ensure Node.js and npm are installed.
   - Clone the repository and navigate to the project directory.
2. **Installation**:
   ```
   npm install
   ```
3. Start the Application:

```
npm start
```

This will launch the application in your default web browser, typically accessible at http://localhost:3000.

## Technology Stack

- UI Framework: React
- State Management: React Hooks
- Styling: CSS
- Communication with Backend: Fetch API

## Maverick Backend

This backend API server is a core component of an AI-powered document chat application, designed to interpret and respond to user queries based on the content of uploaded documents. Leveraging the capabilities of LangChain, Cohere, and Qdrant, it offers a robust and scalable solution for semantic document processing.

## Features

- **Multitenancy Support**: Efficiently handles multiple users by segregating their data using unique group IDs.
- **Binary Quantization**: Utilizes Qdrant's binary quantization for optimal storage and fast retrieval of embeddings.
- **Natural Language Processing**: Empowered by Cohere's LLM, it provides accurate and context-aware responses.
- **Scalable Vector Search**: Integrates with Qdrant for scalable and efficient vector search capabilities.

## How to Use

1. **Set Up Your Environment**:
   - Ensure Python is installed.
   - Clone the repository and navigate to the project directory.
2. **Configuration**:
   - Set environment variables for Cohere API key, Qdrant URL, and Qdrant API key in a `.env` file.
3. **Installation**:
   ```
    pip install -r requirements.txt
   ```
4. **Start the Server**:
   ```
    uvicorn main:app
   ```
   This will launch the FastAPI server, which will be accessible locally.

## Tools and Technologies

- LLM Orchestration: Langchain
- Vector DB and Similarity Search: Qdrant
- API Framework: FastAPI
- LLM Integration: Cohere API

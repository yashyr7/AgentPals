import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from typing import List, Dict
from datetime import datetime
import json
from app.dependencies import get_supabase_client, get_qdrant_client, get_current_user
from app.models.user import User
from ..Chat.common import get_chain,get_retriever,GENERIC_TEMPLATE,manager,get_cohere_client
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

async def async_generator(sync_gen):
    """
    Convert a synchronous generator to an asynchronous one.
    """
    for item in sync_gen:
        yield item
        await asyncio.sleep(0)  # Yield control to the event loop

async def stream_response(client, prompt: str, property_id: str, websocket: WebSocket) -> str:
    """
    Stream response from Cohere and send each chunk through WebSocket.
    """
    try:
        # Start streaming generation from Cohere
        stream = client.chat_stream(
            message=prompt,
            model='command'
        )

         # Convert the stream to an async generator if it isn't already
        if not hasattr(stream, "__aiter__"):
            stream = async_generator(stream)

        full_response = ""
        async for chunk in stream:
            # Log chunk type and available attributes
            logger.info(f"Chunk type: {type(chunk)}; Attributes: {dir(chunk)}")

            # Access the appropriate attribute based on the chunk's type
            if hasattr(chunk, 'text'):
                await manager.send_message(json.dumps({"type": "stream", "content": chunk.text}), property_id)
                full_response += chunk.text
            elif hasattr(chunk, 'other_attribute'):
                # Handle other types of responses if needed
                await manager.send_message(json.dumps({"type": "stream", "content": getattr(chunk, 'other_attribute')}), property_id)
            await asyncio.sleep(0)  # Yield control
            
        return full_response
    except Exception as e:
        await manager.send_message(json.dumps({"type": "error", "content": str(e)}), property_id)
        raise

@router.websocket("/chat/{property_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    property_id: str,
    # current_user: User = Depends(get_current_user),
    supabase=Depends(get_supabase_client),
    qdrant=Depends(get_qdrant_client)
):
    print("Websocket connection established")
    await manager.connect(websocket, property_id)
    # logger.info( f"Connected to property {property_id} with user {current_user.user_id}")
    try:
        retriever = get_retriever(property_id)
        prompt, retriever = get_chain(retriever, GENERIC_TEMPLATE)
        cohere_client = get_cohere_client()

        while True:
            data = await websocket.receive_text()
            logger.info(f"Received message from client: {data}")

            retrieved_docs = await asyncio.to_thread(lambda: retriever.invoke(data))
            context = "".join([doc.page_content for doc in retrieved_docs])

            messages = prompt.format_messages(context=context, question=data)
            prompt_text = " ".join([m.content for m in messages])

            full_response = await stream_response(cohere_client, prompt_text, property_id, websocket)

            source_docs = [{
                "source": doc.metadata['source'],
                "page_number": doc.metadata.get('page_number', 'N/A')
            } for doc in retrieved_docs]

            final_response = {
                "type": "end",
                "full_response": full_response,
                "source_documents": source_docs
            }
            await manager.send_message(json.dumps(final_response), property_id)

            #await asyncio.to_thread(store_conversation, supabase, property_id, current_user.user_id, data, full_response)

    except WebSocketDisconnect:
        manager.disconnect(websocket, property_id)
        logger.info("Client disconnected")
    except Exception as e:
        print(f"Error!: {str(e)}")
        await manager.send_message(json.dumps({"type": "error", "content": str(e)}), property_id)


def store_conversation(supabase, property_id: str, user_id: str, user_message: str, bot_response: str):
    """
    Stores the conversation in the database.
    """
    now = datetime.utcnow().isoformat()
    conversation_data = {
        "property_id": property_id,
        "user_id": user_id,
        "user_message": user_message,
        "bot_response": bot_response,
        "created_at": now,
        "updated_at": now
    }
    supabase.table("conversations").insert(conversation_data).execute()

import uuid
from app.dependencies import get_supabase_client
from fastapi import APIRouter, Depends, HTTPException

from app.models.feedback import FeedbackData

router = APIRouter()

@router.post("/add-feedback")
async def createFeedback(feedback: FeedbackData, supabase: dict = Depends(get_supabase_client)):
    try:
        feedback_id = str(uuid.uuid4())
        response = supabase.table("feedback").insert({
            "feedback_id": feedback_id, 
            "email": feedback.user_email,
            "feedback": feedback.feedback
        }).execute()
        if len(response.data) > 0:
            return {"message": "Feedback added successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to add feedback")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
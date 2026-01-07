from pydantic import BaseModel

class FeedbackData(BaseModel):
    feedback: str
    user_email: str
    
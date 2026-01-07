from pydantic import BaseModel

class DashboardData(BaseModel):
    message: str
    user_email: str
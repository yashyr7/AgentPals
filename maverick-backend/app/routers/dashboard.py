from fastapi import APIRouter, Depends
from ..dependencies import get_current_user
from app.models.dashboard import DashboardData

router = APIRouter()

@router.get("/dashboard", response_model=DashboardData)
async def dashboard(current_user: dict = Depends(get_current_user)):
    return DashboardData(
        message="Welcome to your dashboard!",
        user_email=current_user.email
    )
    
@router.get("/")
def basic(current_user: dict = Depends(get_current_user)):
    return "You have reached agent pals"

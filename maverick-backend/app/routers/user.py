from fastapi import APIRouter, Depends, HTTPException, Response
from datetime import datetime
from app.dependencies import get_supabase_client, get_current_user
from app.models.user import User, UserCreate, UserResponse

router = APIRouter()

@router.post("/create-user", response_model=None, status_code=204)
async def create_user(
    user_data: UserCreate,
    current_user: User = Depends(get_current_user),  # Assuming `User` is the type returned by `get_current_user`
    supabase: dict = Depends(get_supabase_client)
):
    try:
        now = datetime.utcnow().isoformat()

        # Insert or update the user in the public.users table
        supabase.table("users").upsert({
            "user_id": current_user.user_id,  # Assuming `user_id` is the correct attribute
            "email": user_data.email,
            "name": user_data.name,
            "created_at": now,
            "updated_at": now,
        }).execute()

        # Instead of returning anything, just finish the function.
        return Response(status_code=204)

    except Exception as e:
        print(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/get-user-profile", response_model=UserResponse)
async def get_user_profile(
    current_user: User = Depends(get_current_user), 
    supabase: dict = Depends(get_supabase_client)
):
    try:
        # Retrieve user data from the public.users table
        response = supabase.table("users").select("*").eq("user_id", current_user.user_id).single().execute()

        if response.status_code == 200:
            return UserResponse(**response.data)
        else:
            raise HTTPException(status_code=404, detail="User not found")
    except Exception as e:
        print(str(e))
        raise HTTPException(status_code=500, detail=str(e))

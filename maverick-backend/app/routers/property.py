from datetime import datetime
from typing import List
import uuid
from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_current_user, get_supabase_client
from app.models.property import DeletePropertyResponse, EditPropertyResponse, PropertyData, PropertyCreate, PropertyResponse, PropertyUpdate
from app.models.user import User
from ..config import settings

router = APIRouter()

@router.post("/create-property", response_model=PropertyCreate)
async def create_property(property_data: PropertyData, current_user: User = Depends(get_current_user), supabase: dict = Depends(get_supabase_client)):
    try:
        now = datetime.utcnow().isoformat()
        property_id = str(uuid.uuid4())

        # Insert into properties table
        properties_response = supabase.table("properties").insert({
            "property_id": property_id,
            "name": property_data.name,
            "address": property_data.address,
            "metadata": property_data.metadata,
            "created_at": now,
            "updated_at": now
        }).execute()

        # Associate property with the user
        user_properties_response = supabase.table("user_properties").insert({
            "property_id": property_id,
            "user_id": current_user.user_id,
            "created_at": now
        }).execute()

        # Insert an entry into the property_analysis table
        property_analysis_response = supabase.table("property_analysis").insert({
            "property_id": property_id,
            "status": "upload_documents",
            "created_at": now,
            "updated_at": now
        }).execute()
        
        if (len(properties_response.data) > 0 and 
            len(user_properties_response.data) > 0 and 
            len(property_analysis_response.data) > 0):
            return PropertyCreate(
                message="Property added successfully",
                property_id=property_id
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to add property")
    except Exception as e:
        print(str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/edit-property/{property_id}", response_model=EditPropertyResponse)
async def edit_property(
    property_id: str,
    property_update: PropertyUpdate,
    current_user: User = Depends(get_current_user),
    supabase: dict = Depends(get_supabase_client)
):
    try:
        # Check if the property belongs to the user
        ownership_check = supabase.table("user_properties").select("*").eq("property_id", property_id).eq("user_id", current_user.user_id).execute()

        if len(ownership_check.data) == 0:
            raise HTTPException(status_code=403, detail="You do not own this property.")

        now = datetime.utcnow().isoformat()

        # Prepare update data
        update_data = {k: v for k, v in dict(property_update).items() if v is not None}
        update_data["updated_at"] = now

        # Update the property
        response = supabase.table("properties").update(update_data).eq("property_id", property_id).execute()

        if len(response.data) > 0:
            updated_property = PropertyResponse(**response.data[0])
            return EditPropertyResponse(
                message="Property updated successfully",
                property=updated_property
            )
        else:
            raise HTTPException(status_code=404, detail="Property not found or not updated")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/delete-property/{property_id}", response_model=DeletePropertyResponse)
async def delete_property(property_id: str, current_user: User = Depends(get_current_user), supabase: dict = Depends(get_supabase_client)):
    try:
        # Check if the property belongs to the user
        ownership_check = supabase.table("user_properties").select("*").eq("property_id", property_id).eq("user_id", current_user.user_id).execute()

        if len(ownership_check.data) == 0:
            raise HTTPException(status_code=403, detail="You do not own this property.")

        # Delete from user_properties table first
        supabase.table("user_properties").delete().eq("property_id", property_id).eq("user_id", current_user.user_id).execute()

        # Delete from properties table if no other users are associated with it
        remaining_associations = supabase.table("user_properties").select("property_id").eq("property_id", property_id).execute()
        if len(remaining_associations.data) == 0:
            supabase.table("properties").delete().eq("property_id", property_id).execute()

        return DeletePropertyResponse(
            message="Property deleted successfully",
            property_id=property_id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/get-all-properties", response_model=List[PropertyResponse])
async def get_all_properties(current_user: User = Depends(get_current_user), supabase: dict = Depends(get_supabase_client)):
    try:
        # Get all properties for the user
        response = supabase.table("user_properties").select("property_id").eq("user_id", current_user.user_id).execute()
        property_ids = [item['property_id'] for item in response.data]

        # Fetch property details
        properties_response = supabase.table("properties").select("*").in_("property_id", property_ids).execute()

        properties = [PropertyResponse(**property) for property in properties_response.data]
        return properties
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/get-property/{property_id}", response_model=PropertyResponse)
async def get_property(property_id: str, current_user: User = Depends(get_current_user), supabase: dict = Depends(get_supabase_client)):
    try:
        # Check if the user owns the property
        response = supabase.table("user_properties").select("property_id").eq("user_id", current_user.user_id).eq("property_id", property_id).execute()

        if not response.data:
            raise HTTPException(status_code=404, detail="Property not found or not owned by the user")

        # Fetch the property details
        property_response = supabase.table("properties").select("*").eq("property_id", property_id).execute()

        # Explicitly map the property to the PropertyResponse model
        property_detail = PropertyResponse(**property_response.data[0])
        return property_detail
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from fastapi.background import BackgroundTasks
from pydantic import BaseModel
import json

from app.background_tasks.background_analysisV2 import start_analysis_task_v2
from app.models.analysis import AnalysisResponse, AnalysisComponentResult, SourceDocument, StartAnalysisResponse
from app.dependencies import get_supabase_client

router = APIRouter()

@router.get("/analysis/{property_id}", response_model=AnalysisResponse)
async def get_analysis_results(property_id: str, supabase=Depends(get_supabase_client)):
    result = supabase.table('property_analysis').select(
        "status, analysis_results, overall_commentary"
    ).eq("property_id", property_id).single().execute()

    if not result.data:
        return AnalysisResponse(status="not_found", analysis_results=None)

    if result.data["status"] == "pending" or result.data["status"] == "upload_documents":
        return AnalysisResponse(status=result.data["status"], analysis_results=None)

    # Parse the analysis results from the database
    analysis_results = result.data["analysis_results"]
    if isinstance(analysis_results, str):
        analysis_results = json.loads(analysis_results)

    # Transform the raw analysis results into the expected dictionary structure
    parsed_results = {}
    for component, data in analysis_results.items():
        source_documents = [
            SourceDocument(source=doc['source'], page_number=doc.get('page_number', 'N/A'))
            for doc in data['source_documents']
        ]
        parsed_results[component] = AnalysisComponentResult(
            response=data['response'],
            source_documents=source_documents
        )

    # Construct the final response
    analysis_response = AnalysisResponse(
        status=result.data["status"],
        analysis_results=parsed_results,
        overall_commentary=result.data["overall_commentary"]
    )

    return analysis_response


@router.get("/analysisv2/{property_id}", response_model=AnalysisResponse)
async def get_analysis_results_v2(property_id: str, supabase=Depends(get_supabase_client)):
    result = supabase.table('property_analysis_v2').select(
        "status, analysis_results, overall_commentary"
    ).eq("property_id", property_id).single().execute()

    if not result.data:
        return AnalysisResponse(status="not_found", analysis_results=None)

    if result.data["status"] == "pending" or result.data["status"] == "upload_documents":
        return AnalysisResponse(status=result.data["status"], analysis_results=None)

    # Parse the analysis results from the database
    analysis_results = result.data["analysis_results"]
    if isinstance(analysis_results, str):
        analysis_results = json.loads(analysis_results)

    # Transform the raw analysis results into the expected dictionary structure
    parsed_results = {}
    for component, data in analysis_results.items():
        source_documents = [
            SourceDocument(source=doc['source'], page_number=doc.get('page_number', 'N/A'))
            for doc in data['source_documents']
        ]
        parsed_results[component] = AnalysisComponentResult(
            response=data['response'],
            source_documents=source_documents
        )

    # Construct the final response
    analysis_response = AnalysisResponse(
        status=result.data["status"],
        analysis_results=parsed_results,
        overall_commentary=result.data["overall_commentary"]
    )

    return analysis_response

@router.post("/analysisv2/{property_id}/start", response_model=StartAnalysisResponse)
async def start_analysis_v2(property_id: str, background_tasks: BackgroundTasks, supabase=Depends(get_supabase_client)):
    now = datetime.utcnow().isoformat()
    analysis_data = {
        "property_id": property_id,
        "status": "pending",
        "analysis_results": json.dumps({}),
        "overall_commentary": "",
        "created_at": now,
        "updated_at": now
    }
    
    supabase.table('property_analysis_v2').upsert(analysis_data).execute()

    # Start the background task
    background_tasks.add_task(start_analysis_task_v2, property_id)
    
    # Return a response indicating that the analysis has been started
    return StartAnalysisResponse(
        property_id=property_id,
        status="pending",
        message=f"Analysis for property_id {property_id} has been started and is now pending."
    )
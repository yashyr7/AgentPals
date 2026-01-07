from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class SourceDocument(BaseModel):
    source: str
    page_number: Optional[str] = "N/A"

class AnalysisComponentResult(BaseModel):
    response: Dict[str, Any]
    source_documents: List[SourceDocument]

class AnalysisResponse(BaseModel):
    status: str
    analysis_results: Optional[Dict[str, AnalysisComponentResult]] = None
    overall_commentary: Optional[str] = None
    
class StartAnalysisResponse(BaseModel):
    property_id: str
    status: str
    message: str
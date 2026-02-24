from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, ConfigDict


class AnalyzeRequest(BaseModel):
    request_id: str
    schema_version: str
    payload: Dict[str, Any]


class AnalyzeMeta(BaseModel):
    model: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


class AnalyzeResponse(BaseModel):
    request_id: str
    schema_version: str
    result: Dict[str, Any] = Field(default_factory=dict)
    meta: AnalyzeMeta


class ChannelAnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content_strategy: str
    audience_quality: str
    risk_flags: List[str]
    growth_potential: str
    recommendations: List[str]

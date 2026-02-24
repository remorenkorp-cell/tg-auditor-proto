from typing import Any, Dict
from pydantic import BaseModel, Field


class AnalysisPayload(BaseModel):
    data: Dict[str, Any] = Field(default_factory=dict)


class AnalysisResult(BaseModel):
    summary: str = ""
    metrics: Dict[str, Any] = Field(default_factory=dict)

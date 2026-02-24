from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, ConfigDict, conint, conlist, constr

ShortLine = constr(min_length=1, max_length=300)
Lines3to7 = conlist(ShortLine, min_length=3, max_length=7)
Lines0to5 = conlist(ShortLine, min_length=0, max_length=5)


class Scores(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deal_score: conint(ge=0, le=100)
    content_quality: conint(ge=0, le=10)
    audience_signal: conint(ge=0, le=10)
    ad_safety: conint(ge=0, le=10)


class Findings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    style: Lines3to7
    audience_signals: Lines3to7
    ad_risks: Lines3to7
    integration_ideas: Lines3to7


class LLMResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Literal["ok", "risky", "unknown"]
    scores: Scores
    findings: Findings
    recommendations: Lines3to7
    assumptions: Lines0to5

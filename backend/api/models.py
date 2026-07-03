from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    status: str


class FundResponse(BaseModel):
    id: str
    name: str
    aliases: List[str]
    sourceType: str
    sourceUrl: str
    status: str


class FundsResponse(BaseModel):
    funds: List[FundResponse]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    selectedFundId: Optional[str] = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("message must not be blank")
        return normalized


class SourceResponse(BaseModel):
    fundId: Optional[str] = None
    fundName: Optional[str] = None
    url: Optional[str] = None
    sourceType: Optional[str] = None
    fetchedAt: Optional[str] = None


class FundOptionResponse(BaseModel):
    id: str
    name: str
    aliases: List[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    type: str
    answer: str
    sources: List[SourceResponse] = Field(default_factory=list)
    confidence: Optional[str] = None
    reason: Optional[str] = None
    fundId: Optional[str] = None
    fundName: Optional[str] = None
    options: List[FundOptionResponse] = Field(default_factory=list)

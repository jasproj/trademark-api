"""Response models for Trademark Conflict Precheck API."""
from __future__ import annotations
from pydantic import BaseModel, Field

class PhoneticVariant(BaseModel):
    variant: str = Field(..., description="Sound-alike or look-alike name")
    method: str = Field(..., description="How this variant was generated")
    similarity: float = Field(..., description="Similarity score 0-100")

class NiceClass(BaseModel):
    class_number: int = Field(..., description="Nice classification number (1-45)")
    title: str = Field(..., description="Class title")
    confidence: float = Field(..., description="Match confidence 0-100")

class ConflictAnalysis(BaseModel):
    name: str = Field(..., description="The proposed brand name")
    normalized: str = Field(..., description="Cleaned/normalized version")
    risk_level: str = Field("low", description="none / low / moderate / high / critical")
    risk_score: int = Field(0, ge=0, le=100, description="Overall conflict risk 0-100")
    risk_factors: list[str] = Field(default_factory=list, description="Specific risk factors found")
    phonetic_code: str = Field(..., description="Double Metaphone encoding")
    phonetic_variants: list[PhoneticVariant] = Field(default_factory=list)
    suggested_classes: list[NiceClass] = Field(default_factory=list)
    search_tips: list[str] = Field(default_factory=list, description="Recommended USPTO/TESS search queries")
    cached: bool = False

class VariantsResponse(BaseModel):
    name: str
    variants: list[PhoneticVariant] = Field(default_factory=list)
    cached: bool = False

class ClassifyResponse(BaseModel):
    description: str
    suggested_classes: list[NiceClass] = Field(default_factory=list)
    cached: bool = False

class HealthResponse(BaseModel):
    status: str = "ok"
    cache_size: int = 0

class ErrorResponse(BaseModel):
    error: str
    detail: str | None = None

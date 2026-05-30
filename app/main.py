"""Trademark Conflict Precheck API.

Endpoints:
  GET /analyze   — full conflict analysis with risk score
  GET /variants  — phonetic and visual variants only
  GET /classify  — suggest Nice classifications from description
  GET /health    — API status
"""
from __future__ import annotations
import time
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from .cache import cache
from .models import ConflictAnalysis, VariantsResponse, ClassifyResponse, HealthResponse
from .engine import analyze_name, get_variants, classify_description

app = FastAPI(
    title="Trademark Conflict Precheck API",
    description="Analyze brand names for trademark conflict risk. Phonetic variants, Nice classification, and risk scoring. Pure computation, sub-10ms responses.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(GZipMiddleware, minimum_size=1000)

@app.middleware("http")
async def timing(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Response-Time-Ms"] = str(round((time.perf_counter() - t0) * 1000, 1))
    return response

@app.get("/analyze", response_model=ConflictAnalysis, summary="Full conflict analysis", tags=["Analysis"])
async def analyze(
    name: str = Query(..., min_length=2, max_length=100, description="Proposed brand name"),
    industry: str | None = Query(None, max_length=200, description="Industry or product description (improves accuracy)"),
):
    return await analyze_name(name, industry)

@app.get("/variants", response_model=VariantsResponse, summary="Generate name variants", tags=["Analysis"])
async def variants(
    name: str = Query(..., min_length=2, max_length=100, description="Brand name"),
):
    return await get_variants(name)

@app.get("/classify", response_model=ClassifyResponse, summary="Suggest Nice classifications", tags=["Classification"])
async def classify(
    description: str = Query(..., min_length=5, max_length=500, description="Business or product description"),
):
    return await classify_description(description)

@app.get("/health", response_model=HealthResponse, summary="Health check", tags=["Ops"])
async def health():
    return HealthResponse(status="ok", cache_size=cache.size)

@app.get("/", include_in_schema=False)
async def root():
    return {"api": "Trademark Conflict Precheck API", "version": "1.0.0", "docs": "/docs"}

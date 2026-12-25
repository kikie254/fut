"""Minimal API exposing the transparent baseline model."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from fut.model.poisson import predict_score_matrix

app = FastAPI(
    title="FUT Football Intelligence API",
    version="0.1.0",
    description=(
        "Research baseline API. Probabilities are estimates, not guarantees. "
        "This endpoint accepts analyst-supplied expected-goal inputs."
    ),
)


class BaselineRequest(BaseModel):
    home_xg: float = Field(ge=0, le=8, description="Home expected-goals input")
    away_xg: float = Field(ge=0, le=8, description="Away expected-goals input")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "fut-api", "stage": "baseline-only"}


@app.post("/v1/model/baseline")
def baseline(request: BaselineRequest) -> dict:
    try:
        return predict_score_matrix(request.home_xg, request.away_xg)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

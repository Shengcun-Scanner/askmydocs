"""Evaluation status endpoint."""

# Why FastAPI response models? An explicit contract prevents evaluation
# dashboards from mistaking missing scores for successful measured results.
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/eval", tags=["evaluation"])


class EvaluationSummary(BaseModel):
    """Current evaluation availability and the supported metric names."""

    status: str
    metrics: dict[str, float | None]
    message: str


@router.get("/summary", response_model=EvaluationSummary)
async def evaluation_summary() -> EvaluationSummary:
    """Report that evaluation must be run locally rather than fabricate scores."""
    names = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    return EvaluationSummary(
        status="not_run",
        metrics={name: None for name in names},
        message="Run eval/run_ragas.py with a configured evaluation dataset and provider.",
    )

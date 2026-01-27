"""FastAPI service for running Venmito reviews."""

from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import load_settings
from .repo_handler import RepositoryError, get_repo_name_for_review, get_repository_path
from .reviewer import run_review

app = FastAPI(title="Venmito Reviewer API")
settings = load_settings()


class ReviewRequest(BaseModel):
    repo_input: str = Field(..., description="GitHub URL or local path to the repo")
    candidate: Optional[str] = Field(
        None, description="Optional candidate/owner name for grouping output"
    )
    model: Optional[str] = Field(None, description="Model name to use")
    output: Optional[str] = Field(
        None, description="Custom output path for the review report"
    )
    stream: Optional[bool] = Field(
        None, description="Show tool execution logs in server output"
    )


class ReviewResponse(BaseModel):
    report_path: str
    report: str
    repo_path: str
    was_cloned: bool


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/review", response_model=ReviewResponse)
def review(request: ReviewRequest) -> ReviewResponse:
    try:
        candidate = request.candidate or settings.candidate_default
        model = request.model or settings.model
        stream = settings.stream_default if request.stream is None else request.stream

        repo_path_obj, was_cloned = get_repository_path(
            request.repo_input, candidate_name=candidate
        )
        repo_name = get_repo_name_for_review(
            request.repo_input, candidate_name=candidate
        )
        output = (
            request.output
            or f"{settings.output_root}/{repo_name}/review_report.md"
        )
        report = run_review(
            repo_path=str(repo_path_obj),
            repo_name=repo_name,
            model=model,
            output_file=output,
            quiet=not stream,
        )
        return ReviewResponse(
            report_path=output,
            report=report,
            repo_path=str(repo_path_obj),
            was_cloned=was_cloned,
        )
    except (RepositoryError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

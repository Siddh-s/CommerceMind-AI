"""FastAPI interface for the local CommerceMind agent."""
import json
import logging
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from urllib.request import urlopen
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

import monitoring
from starlette.concurrency import run_in_threadpool
from fastapi import Query
import agent
import rag

app = FastAPI(title="CommerceMind AI", version="1.0.0",
              description="Local Olist analytics and review evidence. Set run=true to allow Databricks compute.")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
log = logging.getLogger("uvicorn.error")
slot = threading.Lock()


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=400, examples=["How many orders were placed in 2018?"])
    run: bool = Field(False, description="Allow one read-only Databricks query. May use credits.")


class ReviewQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=400, examples=["What damage did customers report?"])
    stars: int | None = Field(None, ge=1, le=5)
    limit: int = Field(5, ge=1, le=8)


class Source(BaseModel):
    id: int
    text: str
    text_id: str
    similarity: float
    document_id: str | None = None
    stars: int | None = None


class Finding(BaseModel):
    finding: str
    source: Source


class Category(BaseModel):
    stats: dict[str, str | float | int | None]
    findings: list[Finding]


class Result(BaseModel):
    mode: Literal["reviews","sql","hybrid"]
    executed_sql: bool
    sql: str | None = None
    scope: str | None = None
    rows: list[dict[str,str | None]] | None = None
    findings: list[Finding] | None = None
    categories: list[Category] | None = None


class Matches(BaseModel):
    sources: list[Source]


@app.middleware("http")
async def trace(request: Request, call_next):
    started = time.monotonic()
    rid = uuid4().hex
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
    finally:
        endpoint = getattr(request.scope.get("route"), "path", "")
        if endpoint in monitoring.PATHS:
            try:
                await run_in_threadpool(monitoring.record, endpoint, status,
                    (time.monotonic()-started)*1000, request.headers.get("X-CommerceMind-Eval")=="1",
                    getattr(request.state,"mode","unknown"),getattr(request.state,"sources",None),
                    getattr(request.state,"executed",False))
            except Exception:
                log.warning("Measurement unavailable for %s",rid)
    response.headers["X-Request-ID"] = rid
    response.headers["Cache-Control"] = "no-store"
    route = getattr(request.scope.get("route"), "path", "other")
    log.info("request_id=%s route=%s status=%d ms=%d",rid,route,response.status_code,
             (time.monotonic()-started)*1000)
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    errors = [{"field":list(e["loc"]),"reason":e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422,content={"detail":errors})


@contextmanager
def worker():
    if not slot.acquire(blocking=False):
        raise HTTPException(429,"Agent busy. Retry shortly.",headers={"Retry-After":"5"})
    try:
        yield
    except HTTPException:
        raise
    except (TimeoutError,subprocess.TimeoutExpired):
        raise HTTPException(504,"Dependency timed out.") from None
    except (json.JSONDecodeError,KeyError):
        raise HTTPException(502,"Unexpected dependency response.") from None
    except ValueError:
        raise HTTPException(422,"Unsupported question or configuration. Check the supported question patterns.") from None
    except (OSError,RuntimeError,subprocess.SubprocessError):
        raise HTTPException(503,"Check Ollama, local model files or Databricks access.") from None
    except Exception as exc:
        log.error("Agent error type=%s",type(exc).__name__)
        raise HTTPException(500,"Agent request failed.") from None
    finally:
        slot.release()


@app.get("/health")
def health():
    """Check local prerequisites without running a model or starting cloud compute."""
    try:
        with urlopen("http://127.0.0.1:11434/api/tags",timeout=2) as r:
            ollama = any(m["name"]=="qwen3:4b" for m in json.load(r)["models"])
    except (OSError,ValueError,KeyError):
        ollama = False
    try:
        path = Path(Path("local/e5_path.txt").read_text().strip())
        encoder = (path/"model.safetensors").is_file()
    except OSError:
        encoder = False
    checks = dict(ollama_qwen3=ollama,encoder_file=encoder,
                  chroma_file=Path("local/chroma/chroma.sqlite3").is_file())
    return dict(status="ok" if all(checks.values()) else "degraded",
                checks=checks,busy=slot.locked(),databricks="not_checked")


def dispatch(request, body, expected=None):
    with worker():
        mode = agent.route(body.question)
        request.state.mode = mode
        if expected and mode != expected:
            raise HTTPException(422,f"Question routed to {mode}. Use /ask or revise the question.")
        result = agent.ask(body.question,run=body.run)
        result["executed_sql"] = "rows" in result or "categories" in result
        validated = Result.model_validate(result)
        request.state.executed = validated.executed_sql
        if validated.findings is not None:
            request.state.sources = len(validated.findings)
        if validated.categories is not None:
            request.state.sources = sum(len(c.findings) for c in validated.categories)
        return validated


@app.post("/ask",response_model=Result,response_model_exclude_unset=True)
def ask(request: Request, body: Question):
    """Route to review RAG, SQL or combined analysis. Review answers run locally."""
    return dispatch(request, body)


@app.post("/analytics",response_model=Result,response_model_exclude_unset=True)
def analytics(request: Request, body: Question):
    """Preview SQL or execute a supported Gold aggregate."""
    return dispatch(request, body,"sql")


@app.post("/hybrid",response_model=Result,response_model_exclude_unset=True)
def hybrid(request: Request, body: Question):
    """Rank top categories by sales and retrieve low-rated feedback when run is true."""
    return dispatch(request, body,"hybrid")


@app.post("/reviews/search",response_model=Matches,response_model_exclude_unset=True)
def review_search(request: Request, body: ReviewQuery):
    """Search Portuguese texts by meaning without generating a summary."""
    with worker():
        request.state.mode = "search"
        result = Matches(sources=next(rag.retrieve([body.question],body.stars,body.limit)))
        request.state.sources = len(result.sources)
        return result


@app.get("/metrics")
def metrics(hours: int = Query(24,ge=1,le=720), benchmark: bool = False):
    """Recent operational metrics. Excludes health checks and dashboard polling."""
    return monitoring.summary(hours,benchmark)

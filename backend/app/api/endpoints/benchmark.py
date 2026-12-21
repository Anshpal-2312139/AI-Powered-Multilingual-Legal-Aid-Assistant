from fastapi import APIRouter, HTTPException, Query
from app.services.benchmark_service import load_latest_report, run_benchmark

router = APIRouter(prefix="/benchmark", tags=["Benchmark"])


@router.get("/latest")
def get_latest_benchmark():
    """Return the most recently saved Legal RAG benchmark report, if available."""
    report = load_latest_report()
    if report is None:
        return {"available": False, "report": None}
    return {"available": True, "report": report}


@router.post("/run")
def execute_benchmark(
    backend: str = Query("chroma", pattern="^(chroma|numpy|tfidf)$"),
    top_k: int = Query(3, ge=1, le=10),
):
    """Run the curated Legal RAG benchmark comparing baseline vs iterative correction."""
    try:
        report = run_benchmark(backend=backend, top_k=top_k, save_report=True)
        return {"available": True, "report": report}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

from fastapi import FastAPI, HTTPException

from backend.config import load_backend_environment

load_backend_environment()

from backend.models import (
    ResearchReport,
    ResearchRequest,
    WebsiteExtractionRequest,
    WebsiteExtractionResult,
)
from backend.research.analyzer import (
    AnalyzerError,
    MissingOpenAIKeyError,
    analyze_website,
)
from backend.research.website import (
    InvalidWebsiteURLError,
    UnsupportedContentError,
    WebsiteFetchError,
    WebsiteTimeoutError,
    extract_website,
)

app = FastAPI()


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/website/extract", response_model=WebsiteExtractionResult)
async def extract_company_website(
    request: WebsiteExtractionRequest,
) -> WebsiteExtractionResult:
    try:
        result = await extract_website(request.url)
    except InvalidWebsiteURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except WebsiteTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except UnsupportedContentError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except WebsiteFetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return WebsiteExtractionResult(**result.__dict__)


@app.post("/research", response_model=ResearchReport)
async def create_research(request: ResearchRequest) -> ResearchReport:
    try:
        extraction = await extract_website(request.target_url)
        return await analyze_website(
            target_url=request.target_url,
            seller_offering=request.seller_offering,
            website_content=extraction.content,
            source_title=extraction.title,
        )
    except InvalidWebsiteURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except WebsiteTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except UnsupportedContentError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except WebsiteFetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except MissingOpenAIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AnalyzerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

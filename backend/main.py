from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.config import load_backend_environment

load_backend_environment()

from backend.models import (
    ExternalResearchRequest,
    ExternalResearchResult,
    PlannedExternalResearchResult,
    ResearchPlan,
    ResearchReport,
    ResearchRequest,
    WebsiteExtractionRequest,
    WebsiteExtractionResult,
)
from backend.research.analyzer import (
    AnalyzerError,
    MissingOpenAIKeyError,
    analyze_research,
)
from backend.research.planner import (
    InvalidPlannerInputError,
    MissingPlannerOpenAIKeyError,
    PlannerError,
    create_research_plan,
)
from backend.research.website import (
    InvalidWebsiteURLError,
    UnsupportedContentError,
    WebsiteFetchError,
    WebsiteTimeoutError,
    extract_website,
)
from backend.research.tavily import (
    InvalidTargetURLError,
    MissingTavilyKeyError,
    TavilyResearchError,
    research_company_external,
    research_company_from_plan,
)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/research/plan", response_model=ResearchPlan)
async def plan_research(request: ResearchRequest) -> ResearchPlan:
    try:
        return await create_research_plan(
            target_url=request.target_url,
            seller_offering=request.seller_offering,
        )
    except InvalidPlannerInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except MissingPlannerOpenAIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PlannerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/research/planned-external", response_model=PlannedExternalResearchResult)
async def create_planned_external_research(
    request: ResearchRequest,
) -> PlannedExternalResearchResult:
    try:
        plan = await create_research_plan(
            target_url=request.target_url,
            seller_offering=request.seller_offering,
        )
        return await research_company_from_plan(request.target_url, plan)
    except InvalidPlannerInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except MissingPlannerOpenAIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PlannerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except InvalidTargetURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except MissingTavilyKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TavilyResearchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/research/external", response_model=ExternalResearchResult)
async def create_external_research(
    request: ExternalResearchRequest,
) -> ExternalResearchResult:
    try:
        return await research_company_external(request.target_url)
    except InvalidTargetURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except MissingTavilyKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TavilyResearchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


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
        plan = await create_research_plan(
            target_url=request.target_url,
            seller_offering=request.seller_offering,
        )
        external_research = await research_company_from_plan(
            request.target_url,
            plan,
            company_context="\n".join(
                part
                for part in (extraction.description, extraction.content[:4_000])
                if part
            ),
        )
        return await analyze_research(
            target_url=request.target_url,
            seller_offering=request.seller_offering,
            website_content=extraction.content,
            source_title=extraction.title,
            website_url=extraction.final_url,
            external_evidence=external_research.evidence,
            research_plan=plan,
        )
    except InvalidWebsiteURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except WebsiteTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except UnsupportedContentError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except WebsiteFetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except InvalidPlannerInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except MissingPlannerOpenAIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except PlannerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except InvalidTargetURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except MissingTavilyKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TavilyResearchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except MissingOpenAIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AnalyzerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

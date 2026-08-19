from fastapi import FastAPI

from backend.models import (
    BuyingCommitteeMember,
    CompanySnapshot,
    Competitor,
    ConversationAngle,
    DiscoveryQuestion,
    FactualItem,
    ICPCustomers,
    InferredItem,
    RecentSignal,
    ResearchReport,
    ResearchRequest,
    Source,
    TechnologySignal,
    WhatTheySell,
    WhyNowItem,
)

app = FastAPI()


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/research", response_model=ResearchReport)
def create_research(request: ResearchRequest) -> ResearchReport:
    source = Source(
        id="source-1",
        title="Dummy company homepage",
        url=request.target_url,
        source_type="first_party",
        context="Placeholder source used to verify the API contract.",
    )
    fact = FactualItem(
        text="Dummy factual information for API contract verification.",
        source_ids=[source.id],
    )
    inference = InferredItem(
        text="Dummy inferred insight for API contract verification.",
        rationale="This placeholder demonstrates how inferences are labeled.",
        supporting_source_ids=[source.id],
    )

    return ResearchReport(
        target_url=request.target_url,
        seller_offering=request.seller_offering,
        company_name="Dummy Company",
        company_snapshot=CompanySnapshot(
            description=fact,
            industry=fact,
            headquarters=fact,
            business_model=fact,
            company_size=fact,
        ),
        what_they_sell=WhatTheySell(
            products_and_services=[fact],
            categories=[fact],
            positioning=fact,
        ),
        icp_and_customers=ICPCustomers(
            target_customers=[fact],
            company_sizes=[fact],
            industries=[fact],
            customer_segments=[fact],
            customer_examples=[fact],
        ),
        recent_signals=[
            RecentSignal(
                title="Dummy recent signal",
                category="product_launch",
                date=None,
                detail=fact,
            )
        ],
        competitors=[Competitor(name="Dummy Competitor", relevance=fact)],
        technology_signals=[
            TechnologySignal(technology="Dummy Technology", context=fact)
        ],
        strategic_priorities=[inference],
        likely_pain_points=[inference],
        why_now=[WhyNowItem(trigger=fact, relevance=inference)],
        fit_hypotheses=[inference],
        likely_objections=[inference],
        buying_committee=[
            BuyingCommitteeMember(
                role="Dummy decision maker",
                buying_role="economic_buyer",
                why_they_care=inference,
            )
        ],
        discovery_questions=[
            DiscoveryQuestion(
                question="How are you handling this area today?",
                purpose="Validate the dummy fit hypothesis.",
            )
        ],
        conversation_angles=[
            ConversationAngle(topic="Dummy conversation angle", rationale=inference)
        ],
        sources=[source],
    )

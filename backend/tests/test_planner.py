import asyncio
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.main import app
from backend.models import (
    PlanResearchArea,
    PlanSearchQuery,
    PlanTargetRole,
    PlannedExternalResearchResult,
    ResearchPlan,
)
from backend.research.planner import create_research_plan
from backend.research.planner import PlannerError


def make_plan() -> ResearchPlan:
    queries = [
        PlanSearchQuery(
            query=f'"Ramp" "ramp.com" baseline signal {index}',
            research_area="Baseline company intelligence",
            purpose="Establish baseline context without assuming a fact.",
            priority="medium",
            intelligence_type="baseline",
        )
        for index in range(5)
    ]
    queries.extend(
        PlanSearchQuery(
            query=f'"Ramp" "ramp.com" customer support signal {index}',
            research_area="Customer support operations",
            purpose="Investigate a seller-relevant support hypothesis.",
            priority="high",
            intelligence_type="seller_specific",
        )
        for index in range(8)
    )
    return ResearchPlan(
        company_name="Model supplied company",
        seller_offering_summary="AI software for automating Tier 1 customer support.",
        research_objective="Investigate whether support automation could be relevant.",
        priority_research_areas=[
            PlanResearchArea(
                name="Company growth",
                intelligence_type="baseline",
                purpose="Investigate major growth signals.",
                priority="medium",
            ),
            PlanResearchArea(
                name="Customer support operations",
                intelligence_type="seller_specific",
                purpose="Investigate support scale and complexity.",
                priority="high",
            ),
        ],
        target_roles=[
            PlanTargetRole(
                role="Head of Customer Support",
                buying_role="champion",
                reason_to_investigate="Potential owner of support automation outcomes.",
            )
        ],
        pain_hypotheses=["Investigate whether Tier 1 ticket volume creates pressure."],
        trigger_hypotheses=["Investigate whether customer growth is increasing support demand."],
        technology_signals_to_find=["Evidence of customer-support platforms or AI tooling."],
        search_queries=queries,
    )


def test_planner_uses_structured_output_and_seller_context():
    calls = {}

    class FakeResponses:
        async def parse(self, **kwargs):
            calls.update(kwargs)
            return SimpleNamespace(output_parsed=make_plan())

    plan = asyncio.run(
        create_research_plan(
            "https://ramp.com",
            "AI-powered customer support software for automating Tier 1 support",
            client=SimpleNamespace(responses=FakeResponses()),
        )
    )

    assert calls["text_format"] is ResearchPlan
    assert "AI-powered customer support software" in calls["input"]
    assert "No company evidence has been collected" in calls["input"]
    assert "who inside the target" in calls["instructions"]
    assert plan.company_name == "Ramp"
    assert len(plan.search_queries) == 13
    assert sum(
        query.intelligence_type == "seller_specific" for query in plan.search_queries
    ) == 8


def test_plan_endpoint_returns_mocked_plan(monkeypatch):
    calls = {}

    async def fake_create_plan(target_url, seller_offering):
        calls["target_url"] = target_url
        calls["seller_offering"] = seller_offering
        plan = make_plan()
        plan.company_name = "Ramp"
        return plan

    monkeypatch.setattr("backend.main.create_research_plan", fake_create_plan)
    response = TestClient(app).post(
        "/research/plan",
        json={
            "target_url": "https://ramp.com",
            "seller_offering": "AI customer-support automation",
        },
    )

    assert response.status_code == 200
    assert calls == {
        "target_url": "https://ramp.com",
        "seller_offering": "AI customer-support automation",
    }
    body = response.json()
    assert body["company_name"] == "Ramp"
    assert len(body["search_queries"]) == 13
    assert body["target_roles"][0]["role"] == "Head of Customer Support"


def test_planned_external_endpoint_orchestrates_planner_and_tavily(monkeypatch):
    calls = {}
    plan = make_plan()
    plan.company_name = "Ramp"

    async def fake_create_plan(target_url, seller_offering):
        calls["planner"] = (target_url, seller_offering)
        return plan

    async def fake_research_from_plan(target_url, supplied_plan):
        calls["tavily"] = (target_url, supplied_plan)
        return PlannedExternalResearchResult(
            target_url=target_url,
            company_name="Ramp",
            plan=supplied_plan,
            evidence=[],
        )

    monkeypatch.setattr("backend.main.create_research_plan", fake_create_plan)
    monkeypatch.setattr("backend.main.research_company_from_plan", fake_research_from_plan)

    response = TestClient(app).post(
        "/research/planned-external",
        json={
            "target_url": "https://ramp.com",
            "seller_offering": "AI customer-support automation",
        },
    )

    assert response.status_code == 200
    assert calls["planner"] == (
        "https://ramp.com",
        "AI customer-support automation",
    )
    assert calls["tavily"] == ("https://ramp.com", plan)
    assert response.json()["plan"]["company_name"] == "Ramp"


def test_planner_rejects_generic_search_query():
    plan = make_plan()
    plan.search_queries[0].query = "latest funding news"

    class FakeResponses:
        async def parse(self, **kwargs):
            return SimpleNamespace(output_parsed=plan)

    try:
        asyncio.run(
            create_research_plan(
                "https://ramp.com",
                "AI customer-support automation",
                client=SimpleNamespace(responses=FakeResponses()),
            )
        )
    except PlannerError as exc:
        assert str(exc) == "OpenAI returned a search query without the target company."
    else:
        raise AssertionError("Expected a generic query to be rejected.")


def test_plan_endpoint_rejects_invalid_url():
    response = TestClient(app).post(
        "/research/plan",
        json={
            "target_url": "not-a-url",
            "seller_offering": "AI customer-support automation",
        },
    )

    assert response.status_code == 422

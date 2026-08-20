import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.models import (
    CompanySnapshot,
    ExternalEvidence,
    FactualItem,
    ICPCustomers,
    PlanSearchQuery,
    PlannedExternalEvidence,
    PlannedExternalResearchResult,
    ResearchPlan,
    ResearchReport,
    WhatTheySell,
)
from backend.research.analyzer import (
    WEBSITE_SOURCE_ID,
    AnalyzerError,
    analyze_research,
    analyze_website,
)
from backend.research.tavily import TavilyResearchError
from backend.research.website import WebsiteExtraction


def make_report() -> ResearchReport:
    empty_fact = FactualItem(text="", source_ids=[])
    return ResearchReport(
        target_url="model supplied URL",
        seller_offering="model supplied offering",
        company_name="Example Co",
        company_snapshot=CompanySnapshot(
            description=FactualItem(
                text="Example Co sells expense software.",
                source_ids=[WEBSITE_SOURCE_ID],
            ),
            industry=empty_fact,
            business_model=empty_fact,
        ),
        what_they_sell=WhatTheySell(
            products_and_services=[], categories=[], positioning=empty_fact
        ),
        icp_and_customers=ICPCustomers(
            target_customers=[],
            company_sizes=[],
            industries=[],
            customer_segments=[],
            customer_examples=[],
        ),
        recent_signals=[],
        competitors=[],
        technology_signals=[],
        strategic_priorities=[],
        likely_pain_points=[],
        why_now=[],
        fit_hypotheses=[],
        likely_objections=[],
        buying_committee=[],
        discovery_questions=[],
        conversation_angles=[],
        sources=[],
    )


def make_plan() -> ResearchPlan:
    return ResearchPlan(
        company_name="Example",
        seller_offering_summary="Workflow automation software.",
        research_objective="Investigate workflow automation fit.",
        priority_research_areas=[],
        target_roles=[],
        pain_hypotheses=["Investigate whether manual workflows create friction."],
        trigger_hypotheses=["Investigate whether growth increases workflow volume."],
        technology_signals_to_find=["Workflow and integration tools."],
        search_queries=[
            PlanSearchQuery(
                query=f"Example workflow signal {index}",
                research_area="Workflow operations",
                purpose="Investigate workflow evidence.",
                priority="high",
                intelligence_type="seller_specific" if index >= 5 else "baseline",
            )
            for index in range(12)
        ],
    )


def test_analyzer_uses_structured_output_and_normalizes_source():
    calls = {}

    class FakeResponses:
        async def parse(self, **kwargs):
            calls.update(kwargs)
            return SimpleNamespace(output_parsed=make_report())

    fake_client = SimpleNamespace(responses=FakeResponses())
    report = asyncio.run(
        analyze_website(
            "https://example.com",
            "Workflow automation",
            "Example Co sells expense software.",
            source_title="Example Co",
            client=fake_client,
        )
    )

    assert calls["text_format"] is ResearchReport
    assert "<research_evidence_json>" in calls["input"]
    assert "Example Co sells expense software." in calls["input"]
    assert report.target_url == "https://example.com"
    assert report.seller_offering == "Workflow automation"
    assert report.sources[0].id == WEBSITE_SOURCE_ID
    assert report.sources[0].url == "https://example.com"


def test_analyzer_assigns_external_source_ids_and_supplies_normalized_evidence():
    calls = {}
    model_report = make_report()
    model_report.company_snapshot.description.source_ids = ["external-001"]

    class FakeResponses:
        async def parse(self, **kwargs):
            calls.update(kwargs)
            return SimpleNamespace(output_parsed=model_report)

    external = ExternalEvidence(
        title="Example Co raises Series A",
        url="https://news.example.com/example-series-a",
        content="Example Co raised $20 million from investors.",
        publication_date="2026-08-01",
        research_category="funding_financing",
    )
    report = asyncio.run(
        analyze_research(
            "https://example.com",
            "Workflow automation",
            "Example Co sells expense software.",
            source_title="Example Co",
            website_url="https://www.example.com/",
            external_evidence=[external],
            client=SimpleNamespace(responses=FakeResponses()),
        )
    )

    evidence_json = calls["input"].split("<research_evidence_json>\n", 1)[1].split(
        "\n</research_evidence_json>", 1
    )[0]
    supplied_evidence = json.loads(evidence_json)
    assert [item["source_id"] for item in supplied_evidence] == [
        WEBSITE_SOURCE_ID,
        "external-001",
    ]
    assert supplied_evidence[1]["content"] == external.content
    assert [source.id for source in report.sources] == [
        WEBSITE_SOURCE_ID,
        "external-001",
    ]
    assert report.sources[0].source_type == "first_party"
    assert report.sources[0].url == "https://www.example.com/"
    assert report.sources[1].source_type == "external"
    assert report.sources[1].url == external.url


def test_analyzer_receives_plan_as_context_and_preserves_quality_metadata():
    calls = {}

    class FakeResponses:
        async def parse(self, **kwargs):
            calls.update(kwargs)
            return SimpleNamespace(output_parsed=make_report())

    evidence = PlannedExternalEvidence(
        title="Example workflow report",
        url="https://reuters.com/example-workflow",
        content="Example reported growth in workflow volume.",
        research_category="Workflow operations",
        research_area="Workflow operations",
        search_purpose="Investigate workflow evidence.",
        intelligence_type="seller_specific",
        priority="high",
        source_quality="high_quality_news",
    )
    plan = make_plan()

    report = asyncio.run(
        analyze_research(
            "https://example.com",
            "Workflow automation",
            "Example homepage evidence.",
            external_evidence=[evidence],
            research_plan=plan,
            client=SimpleNamespace(responses=FakeResponses()),
        )
    )

    assert "<research_plan_context_json_not_evidence>" in calls["input"]
    assert "manual workflows create friction" in calls["input"]
    assert "high_quality_news" in calls["input"]
    assert "plan itself must never be cited" in calls["instructions"]
    assert "community/forum" in calls["instructions"]
    assert "Source quality: high_quality_news." in report.sources[1].context


def test_analyzer_rejects_invented_source_ids():
    model_report = make_report()
    model_report.company_snapshot.description.source_ids = ["invented-source"]

    class FakeResponses:
        async def parse(self, **kwargs):
            return SimpleNamespace(output_parsed=model_report)

    with pytest.raises(AnalyzerError, match="unknown sources"):
        asyncio.run(
            analyze_research(
                "https://example.com",
                "Workflow automation",
                "Homepage evidence",
                external_evidence=[],
                client=SimpleNamespace(responses=FakeResponses()),
            )
        )


def test_analyzer_rejects_invalid_model_output():
    class FakeResponses:
        async def parse(self, **kwargs):
            return SimpleNamespace(output_parsed={"not": "a research report"})

    with pytest.raises(AnalyzerError, match="invalid research report"):
        asyncio.run(
            analyze_research(
                "https://example.com",
                "Workflow automation",
                "Homepage evidence",
                external_evidence=[],
                client=SimpleNamespace(responses=FakeResponses()),
            )
        )


def test_research_endpoint_orchestrates_extraction_and_analysis(monkeypatch):
    calls = {}

    async def fake_extract(url):
        calls["extracted_url"] = url
        return WebsiteExtraction(
            source_url=url,
            final_url=url,
            title="Example Co",
            description=None,
            language="en",
            content="Homepage evidence",
            content_length=17,
            truncated=False,
            http_status=200,
            content_type="text/html",
        )

    async def fake_analyze(**kwargs):
        calls["analysis"] = kwargs
        report = make_report()
        report.target_url = kwargs["target_url"]
        report.seller_offering = kwargs["seller_offering"]
        return report

    plan = make_plan()

    async def fake_create_plan(target_url, seller_offering):
        calls["planning"] = (target_url, seller_offering)
        return plan

    async def fake_external_research(target_url, supplied_plan, company_context):
        calls["external"] = (target_url, supplied_plan, company_context)
        return PlannedExternalResearchResult(
            target_url=target_url,
            company_name="Example Co",
            plan=supplied_plan,
            evidence=[
                PlannedExternalEvidence(
                    title="Example Co funding",
                    url="https://news.example.com/example-funding",
                    content="Example Co raised new funding.",
                    publication_date="2026-08-01",
                    research_category="Company growth",
                    research_area="Company growth",
                    search_purpose="Investigate growth evidence.",
                    intelligence_type="baseline",
                    priority="medium",
                    source_quality="professional_business",
                )
            ],
        )

    monkeypatch.setattr("backend.main.extract_website", fake_extract)
    monkeypatch.setattr("backend.main.create_research_plan", fake_create_plan)
    monkeypatch.setattr("backend.main.research_company_from_plan", fake_external_research)
    monkeypatch.setattr("backend.main.analyze_research", fake_analyze)

    response = TestClient(app).post(
        "/research",
        json={
            "target_url": "https://example.com",
            "seller_offering": "Workflow automation",
        },
    )

    assert response.status_code == 200
    assert calls["extracted_url"] == "https://example.com"
    assert calls["planning"] == ("https://example.com", "Workflow automation")
    assert calls["external"] == (
        "https://example.com",
        plan,
        "Homepage evidence",
    )
    assert calls["analysis"] == {
        "target_url": "https://example.com",
        "seller_offering": "Workflow automation",
        "website_content": "Homepage evidence",
        "source_title": "Example Co",
        "website_url": "https://example.com",
        "external_evidence": [
            PlannedExternalEvidence(
                title="Example Co funding",
                url="https://news.example.com/example-funding",
                content="Example Co raised new funding.",
                publication_date="2026-08-01",
                research_category="Company growth",
                research_area="Company growth",
                search_purpose="Investigate growth evidence.",
                intelligence_type="baseline",
                priority="medium",
                source_quality="professional_business",
            )
        ],
        "research_plan": plan,
    }
    assert response.json()["company_name"] == "Example Co"


def test_research_endpoint_returns_clean_tavily_failure(monkeypatch):
    async def fake_extract(url):
        return WebsiteExtraction(
            source_url=url,
            final_url=url,
            title="Example Co",
            description=None,
            language="en",
            content="Homepage evidence",
            content_length=17,
            truncated=False,
            http_status=200,
            content_type="text/html",
        )

    async def fake_create_plan(target_url, seller_offering):
        return make_plan()

    async def fake_external_research(target_url, plan, company_context):
        raise TavilyResearchError("Tavily external research request failed.")

    monkeypatch.setattr("backend.main.extract_website", fake_extract)
    monkeypatch.setattr("backend.main.create_research_plan", fake_create_plan)
    monkeypatch.setattr("backend.main.research_company_from_plan", fake_external_research)

    response = TestClient(app).post(
        "/research",
        json={
            "target_url": "https://example.com",
            "seller_offering": "Workflow automation",
        },
    )

    assert response.status_code == 502
    assert response.json() == {"detail": "Tavily external research request failed."}

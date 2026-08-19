import asyncio
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.main import app
from backend.models import (
    CompanySnapshot,
    FactualItem,
    ICPCustomers,
    ResearchReport,
    WhatTheySell,
)
from backend.research.analyzer import WEBSITE_SOURCE_ID, analyze_website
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
    assert "<homepage_evidence>" in calls["input"]
    assert "Example Co sells expense software." in calls["input"]
    assert report.target_url == "https://example.com"
    assert report.seller_offering == "Workflow automation"
    assert report.sources[0].id == WEBSITE_SOURCE_ID
    assert report.sources[0].url == "https://example.com"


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

    monkeypatch.setattr("backend.main.extract_website", fake_extract)
    monkeypatch.setattr("backend.main.analyze_website", fake_analyze)

    response = TestClient(app).post(
        "/research",
        json={
            "target_url": "https://example.com",
            "seller_offering": "Workflow automation",
        },
    )

    assert response.status_code == 200
    assert calls["extracted_url"] == "https://example.com"
    assert calls["analysis"] == {
        "target_url": "https://example.com",
        "seller_offering": "Workflow automation",
        "website_content": "Homepage evidence",
        "source_title": "Example Co",
    }
    assert response.json()["company_name"] == "Example Co"

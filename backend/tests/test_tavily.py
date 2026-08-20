import ssl

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.models import PlanSearchQuery, ResearchPlan
from backend.research.tavily import (
    TavilyResearchError,
    SearchQuery,
    _create_tavily_client,
    _classify_source_quality,
    _normalize_planned_results,
    _normalize_results,
    generate_queries,
    normalize_planned_query,
    research_company_external,
    research_company_from_plan,
)


class FakeTavilyClient:
    def __init__(self):
        self.calls = []

    async def search(self, query, **kwargs):
        self.calls.append((query, kwargs))
        category_number = len(self.calls)
        return {
            "results": [
                {
                    "title": f"Acme Evidence {category_number}",
                    "url": f"https://news.example.com/story-{category_number}?utm_source=test",
                    "content": f"Acme relevant snippet for {query}",
                    "published_date": "2026-08-01" if kwargs["topic"] == "news" else None,
                },
                {
                    "title": "Acme Duplicate",
                    "url": "https://www.publisher.com/shared/#section",
                    "content": (
                        "Acme funding acquisition partnership product launch executive CEO "
                        "hiring competitors engineering technology evidence"
                    ),
                },
                {
                    "title": "First party result",
                    "url": "https://blog.acme.com/announcement",
                    "content": "Should be excluded",
                },
            ]
        }


class FailingTavilyClient:
    async def search(self, query, **kwargs):
        raise RuntimeError("diagnostic from Tavily SDK")


def make_planned_search_plan() -> ResearchPlan:
    queries = [
        PlanSearchQuery(
            query=(
                'site:ramp.com "Ramp" ("customer support" OR Zendesk OR Intercom)'
                if index == 0
                else f'"Ramp" baseline company signal {index}'
            ),
            research_area="Baseline company intelligence",
            purpose="Investigate baseline company context.",
            priority="medium",
            intelligence_type="baseline",
        )
        for index in range(5)
    ]
    queries.extend(
        PlanSearchQuery(
            query=f'"Ramp" customer support CX automation hiring {index}',
            research_area="Customer support operations",
            purpose="Investigate customer support automation and scale.",
            priority="high",
            intelligence_type="seller_specific",
        )
        for index in range(7)
    )
    return ResearchPlan(
        company_name="Ramp",
        seller_offering_summary="AI customer-support automation.",
        research_objective="Investigate support automation fit.",
        priority_research_areas=[],
        target_roles=[],
        pain_hypotheses=[],
        trigger_hypotheses=[],
        technology_signals_to_find=[],
        search_queries=queries,
    )


class PlannedFakeTavilyClient:
    def __init__(self):
        self.calls = []

    async def search(self, query, **kwargs):
        self.calls.append((query, kwargs))
        call_number = len(self.calls)
        if call_number == 1:
            return {
                "results": [
                    {
                        "title": "Ramp expands its customer support organization",
                        "url": "https://www.reuters.com/ramp-support?utm_source=test",
                        "content": "Ramp is investing in customer support automation.",
                    },
                    {
                        "title": "i-80 Gold earnings transcript",
                        "url": "https://example.com/i80",
                        "content": "Production should ramp during the quarter.",
                    },
                    {
                        "title": "RAMP ransomware launches a forum",
                        "url": "https://security.example.com/ramp-forum",
                        "content": "The RAMP cybercrime forum targets companies.",
                    },
                    {
                        "title": "Customer Support Careers at Ramp",
                        "url": "https://ramp.com/careers/support",
                        "content": "Ramp customer support career opportunities.",
                    },
                    {
                        "title": "Ramp customer support discussion",
                        "url": "https://www.reddit.com/r/startups/ramp-support",
                        "content": "Community discussion about Ramp customer support.",
                    },
                    {
                        "title": "Customer Support Specialist - Ramp",
                        "url": "https://boards.greenhouse.io/ramp/jobs/123",
                        "content": "A customer support job serving Ramp customers.",
                    },
                ]
            }
        if call_number == 6:
            return {
                "results": [
                    {
                        "title": "Ramp expands its customer support organization",
                        "url": "https://reuters.com/ramp-support#details",
                        "content": "Ramp support automation may help its growing customer base.",
                    }
                ]
            }
        return {"results": []}


def test_default_tavily_client_uses_system_truststore(monkeypatch):
    captured = {}

    class FakeHttpClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    class FakeSdkClient:
        def __init__(self, **kwargs):
            captured["sdk_client"] = kwargs["client"]
            captured["api_key"] = kwargs["api_key"]

    monkeypatch.setattr("backend.research.tavily.httpx.AsyncClient", FakeHttpClient)
    monkeypatch.setattr("tavily.AsyncTavilyClient", FakeSdkClient)

    sdk_client, http_client = _create_tavily_client("test-key")

    assert sdk_client is not None
    assert captured["sdk_client"] is http_client
    assert captured["api_key"] == "test-key"
    assert captured["base_url"] == "https://api.tavily.com"
    assert isinstance(captured["verify"], ssl.SSLContext)
    assert captured["verify"].verify_mode == ssl.CERT_REQUIRED
    assert captured["verify"].check_hostname is True


def test_generate_queries_covers_each_research_category():
    queries = generate_queries("https://www.acme.com/products")

    assert {query.category for query in queries} == {
        "recent_company_news",
        "funding_financing",
        "acquisitions",
        "partnerships",
        "product_launches",
        "leadership_changes",
        "hiring_expansion",
        "competitors",
        "technology_engineering",
    }
    assert all('"Acme" "acme.com"' in query.query for query in queries)


def test_planned_query_normalization_removes_search_engine_syntax():
    query = normalize_planned_query(
        'site:ramp.com "Ramp" ("customer support" OR Zendesk OR Intercom)',
        "Ramp",
        "ramp.com",
    )

    assert query == "Ramp customer support Zendesk Intercom"
    assert "site:" not in query
    assert "OR" not in query
    assert '"' not in query


def test_source_quality_classification():
    assert _classify_source_quality("https://ramp.com/careers", "ramp.com") == "first_party_official"
    assert _classify_source_quality("https://reuters.com/story", "ramp.com") == "high_quality_news"
    assert _classify_source_quality("https://linkedin.com/company/ramp", "ramp.com") == "professional_business"
    assert _classify_source_quality("https://boards.greenhouse.io/ramp", "ramp.com") == "job_career"
    assert _classify_source_quality("https://reddit.com/r/startups", "ramp.com") == "community_forum"
    assert _classify_source_quality("https://example.com/story", "ramp.com") == "unknown"


def test_planned_company_identity_rejects_alternate_ramp_meanings():
    search_query = PlanSearchQuery(
        query="Ramp",
        research_area="Baseline",
        purpose="Investigate evidence",
        priority="medium",
        intelligence_type="baseline",
    )
    responses = [
        (
            search_query,
            "Ramp",
            {
                "results": [
                    {
                        "title": "Ramp Management and Control Handbook",
                        "url": "https://ops.fhwa.dot.gov/publications/ramp-handbook",
                        "content": "Guidance for highway traffic ramp management and metering.",
                    },
                    {
                        "title": "Ramp Network Achieves SOC Type 2 Compliance",
                        "url": "https://rampnetwork.com/news/soc-2",
                        "content": "Ramp Network announced compliance for its crypto platform.",
                    },
                    {
                        "title": "Ramp Network Support Center",
                        "url": "https://support.rampnetwork.com/help",
                        "content": "Support documentation for the Ramp Network crypto platform.",
                    },
                    {
                        "title": "Ramp Interactive customer support services",
                        "url": "https://rampinteractive.com/support",
                        "content": "Ramp Interactive provides digital business services.",
                    },
                    {
                        "title": "Ramp Help Center",
                        "url": "https://support.ramp.com/help",
                        "content": "Official customer help and support documentation.",
                    },
                    {
                        "title": "Ramp raises new funding at higher valuation",
                        "url": "https://reuters.com/technology/ramp-funding",
                        "content": "The fintech company raised capital from investors.",
                    },
                    {
                        "title": "Ramp hiring Customer Support Specialists",
                        "url": "https://boards.greenhouse.io/ramp/jobs/456",
                        "content": "The company is hiring support employees for Ramp customers.",
                    },
                    {
                        "title": "Ramp expands its expense management platform",
                        "url": "https://www.paymentsdive.com/news/ramp-expansion",
                        "content": "Ramp launched new software for corporate finance customers.",
                    },
                ]
            },
        )
    ]

    evidence = _normalize_planned_results(
        responses,
        "Ramp",
        "ramp.com",
        "Corporate cards, financial operations, and expense management software.",
    )

    urls = {item.url for item in evidence}
    assert "https://ops.fhwa.dot.gov/publications/ramp-handbook" not in urls
    assert "https://rampnetwork.com/news/soc-2" not in urls
    assert "https://support.rampnetwork.com/help" not in urls
    assert "https://rampinteractive.com/support" not in urls
    assert "https://support.ramp.com/help" in urls
    assert "https://reuters.com/technology/ramp-funding" in urls
    assert "https://boards.greenhouse.io/ramp/jobs/456" in urls
    assert "https://www.paymentsdive.com/news/ramp-expansion" in urls


@pytest.mark.anyio
async def test_planned_research_executes_bounded_plan_and_preserves_intent_metadata():
    client = PlannedFakeTavilyClient()
    plan = make_planned_search_plan()

    result = await research_company_from_plan(
        "https://ramp.com", plan, client=client
    )

    assert len(client.calls) == 12
    assert any("baseline company" in query for query, _ in client.calls)
    assert any("customer support CX" in query for query, _ in client.calls)
    assert all(options["max_results"] == 3 for _, options in client.calls)
    assert all("site:" not in query and '"' not in query for query, _ in client.calls)
    assert not any("i80" in item.url or "ramp-forum" in item.url for item in result.evidence)

    by_quality = {item.source_quality: item for item in result.evidence}
    assert "first_party_official" in by_quality
    assert "high_quality_news" in by_quality
    assert "job_career" in by_quality
    assert "community_forum" in by_quality

    reuters_items = [item for item in result.evidence if "reuters.com" in item.url]
    assert len(reuters_items) == 1
    assert reuters_items[0].research_area == "Customer support operations"
    assert reuters_items[0].search_purpose == "Investigate customer support automation and scale."
    assert reuters_items[0].intelligence_type == "seller_specific"
    assert reuters_items[0].priority == "high"


def test_ramp_relevance_and_category_filters_reject_manual_false_positives():
    responses = [
        (
            SearchQuery("funding_financing", "unused", "news"),
            {
                "results": [
                    {
                        "title": "i-80 Gold earnings transcript",
                        "url": "https://example.com/i80-gold",
                        "content": "Production should ramp during the next quarter.",
                    },
                    {
                        "title": "Etched raises $120 million for AI chips",
                        "url": "https://example.com/etched-funding",
                        "content": "The startup joins Ramp and other companies in the market.",
                    },
                    {
                        "title": "Ramp raises $300 million at a new valuation",
                        "url": "https://example.com/ramp-funding",
                        "content": "Investors backed the corporate card company in a financing round.",
                    },
                ]
            },
        ),
        (
            SearchQuery("acquisitions", "unused", "news"),
            {
                "results": [
                    {
                        "title": "Paramount merger receives approval",
                        "url": "https://example.com/paramount-merger",
                        "content": "Advertising spending may ramp after the merger.",
                    }
                ]
            },
        ),
        (
            SearchQuery("leadership_changes", "unused", "news"),
            {
                "results": [
                    {
                        "title": "Ondas appoints a new chief executive",
                        "url": "https://example.com/ondas-leadership",
                        "content": "The CEO plans to ramp commercial operations.",
                    }
                ]
            },
        ),
        (
            SearchQuery("product_launches", "unused", "news"),
            {
                "results": [
                    {
                        "title": "RAMP ransomware launches a new hacking forum",
                        "url": "https://example.com/ramp-ransomware",
                        "content": "The RAMP cybercrime forum released a new feature.",
                    }
                ]
            },
        ),
        (
            SearchQuery("partnerships", "unused", "news"),
            {
                "results": [
                    {
                        "title": "Ramp raises additional financing",
                        "url": "https://example.com/ramp-funding-wrong-category",
                        "content": "The funding round increased Ramp's valuation.",
                    },
                    {
                        "title": "Ramp partners with Sage",
                        "url": "https://example.com/ramp-partnership",
                        "content": "The companies announced a product collaboration.",
                    },
                ]
            },
        ),
        (
            SearchQuery("technology_engineering", "unused", "general"),
            {
                "results": [
                    {
                        "title": "Ramp hiring backend software engineers",
                        "url": "https://jobs.example.com/ramp-engineering",
                        "content": "The engineering job describes Ramp's cloud infrastructure.",
                    }
                ]
            },
        ),
    ]

    evidence = _normalize_results(responses, "Ramp", "ramp.com")

    assert [(item.url, item.research_category) for item in evidence] == [
        ("https://example.com/ramp-funding", "funding_financing"),
        ("https://example.com/ramp-partnership", "partnerships"),
        ("https://jobs.example.com/ramp-engineering", "technology_engineering"),
    ]


@pytest.mark.anyio
async def test_external_research_normalizes_deduplicates_and_excludes_first_party():
    fake_client = FakeTavilyClient()

    result = await research_company_external("https://acme.com", client=fake_client)

    assert result.company_name == "Acme"
    assert len(fake_client.calls) == 9
    assert len(result.evidence) == 10
    assert sum(item.url.startswith("https://www.publisher.com") for item in result.evidence) == 1
    assert not any("acme.com" in item.url for item in result.evidence)
    first = result.evidence[0]
    assert first.model_dump() == {
        "title": "Acme Evidence 1",
        "url": "https://news.example.com/story-1?utm_source=test",
        "source_type": "external",
        "content": (
            'Acme relevant snippet for "Acme" "acme.com" recent company news'
        ),
        "publication_date": "2026-08-01",
        "research_category": "recent_company_news",
    }
    assert fake_client.calls[0][1]["search_depth"] == "basic"
    assert fake_client.calls[0][1]["exclude_domains"] == ["acme.com"]


@pytest.mark.anyio
async def test_external_research_logs_underlying_error_but_raises_safe_error(caplog):
    with pytest.raises(TavilyResearchError) as exc_info:
        await research_company_external(
            "https://acme.com", client=FailingTavilyClient()
        )

    assert str(exc_info.value) == "Tavily external research request failed."
    assert "diagnostic from Tavily SDK" in caplog.text
    assert "category=recent_company_news company_domain=acme.com" in caplog.text


def test_external_endpoint_uses_normalized_service(monkeypatch):
    async def fake_research(target_url):
        return await research_company_external(target_url, client=FakeTavilyClient())

    monkeypatch.setattr("backend.main.research_company_external", fake_research)
    response = TestClient(app).post(
        "/research/external", json={"target_url": "https://acme.com"}
    )

    assert response.status_code == 200
    assert response.json()["company_name"] == "Acme"
    assert response.json()["evidence"][0]["source_type"] == "external"


def test_external_endpoint_rejects_invalid_target_url():
    response = TestClient(app).post(
        "/research/external", json={"target_url": "not-a-url"}
    )
    assert response.status_code == 422


def test_external_endpoint_does_not_expose_underlying_error(monkeypatch):
    async def fake_research(target_url):
        raise TavilyResearchError("Tavily external research request failed.") from RuntimeError(
            "sensitive SDK detail"
        )

    monkeypatch.setattr("backend.main.research_company_external", fake_research)
    response = TestClient(app).post(
        "/research/external", json={"target_url": "https://acme.com"}
    )

    assert response.status_code == 502
    assert response.json() == {"detail": "Tavily external research request failed."}
    assert "sensitive SDK detail" not in response.text

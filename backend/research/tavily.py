import logging
import os
import re
import ssl
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
import truststore

from backend.models import (
    ExternalEvidence,
    ExternalResearchResult,
    PlanSearchQuery,
    PlannedExternalEvidence,
    PlannedExternalResearchResult,
    ResearchPlan,
    SourceQuality,
)

logger = logging.getLogger(__name__)

MAX_RESULTS_PER_QUERY = 3
TRACKING_PARAMETERS = {"fbclid", "gclid", "mc_cid", "mc_eid"}
CATEGORY_PATTERNS = {
    "funding_financing": re.compile(
        r"\b(fundraising|funding|financing|financed|investment|investor|valuation|"
        r"venture capital|seed round|series [a-z]|raises?|raised|capital round)\b",
        re.IGNORECASE,
    ),
    "acquisitions": re.compile(
        r"\b(acquisition|acquisitions|acquire[ds]?|acquiring|merger|merge[ds]?|"
        r"merging|takeover|buys?|bought)\b",
        re.IGNORECASE,
    ),
    "partnerships": re.compile(
        r"\b(partnership|partner(?:ed|ing|s)?|collaboration|collaborat(?:e|ed|es|ing)|"
        r"alliance|teams? up|joint venture)\b",
        re.IGNORECASE,
    ),
    "product_launches": re.compile(
        r"\b(product launch|launch(?:ed|es|ing)?|release[ds]?|released|releasing|"
        r"introduc(?:e|ed|es|ing)|unveil(?:ed|s|ing)?|debut(?:ed|s|ing)?|"
        r"new product|new feature)\b",
        re.IGNORECASE,
    ),
    "leadership_changes": re.compile(
        r"\b(appoint(?:ed|ment|s|ing)?|executive hire|leadership change|"
        r"chief [a-z ]+ officer|ceo|cfo|cto|coo|joins? as|named .{0,40} (?:chief|ceo|cfo|cto|coo))\b",
        re.IGNORECASE,
    ),
    "hiring_expansion": re.compile(
        r"\b(hiring|recruit(?:ing|ment)?|job openings?|careers?|headcount|expansion|"
        r"expand(?:ed|s|ing)?|new office|new market|international growth)\b",
        re.IGNORECASE,
    ),
    "competitors": re.compile(
        r"\b(competitors?|competition|alternatives?|versus|vs\.?|market landscape|"
        r"competes? with|rivals?)\b",
        re.IGNORECASE,
    ),
    "technology_engineering": re.compile(
        r"\b(engineering|engineers?|technology|tech stack|infrastructure|platform|"
        r"architecture|developer|software|data stack|cloud|api|apis|job|jobs|hiring)\b",
        re.IGNORECASE,
    ),
}
RAMP_DISAMBIGUATION_PATTERN = re.compile(
    r"\bramp (?:ransomware|malware|cybercrime|hacking forum|forum)\b",
    re.IGNORECASE,
)
RAMP_TRANSPORTATION_PATTERN = re.compile(
    r"\b(highway|freeway|roadway|traffic|interchange|transportation|ramp metering|"
    r"on-ramp|off-ramp)\b",
    re.IGNORECASE,
)
BUSINESS_CONTEXT_PATTERN = re.compile(
    r"\b(company|startup|business|fintech|funding|fundrais|financ|investor|valuation|"
    r"customer|employee|executive|ceo|software|platform|product|service|technology|"
    r"launch|partner|acqui|hiring|job|career|revenue|market)\w*\b",
    re.IGNORECASE,
)
INTENT_STOP_WORDS = {
    "about",
    "baseline",
    "company",
    "current",
    "evidence",
    "find",
    "investigate",
    "latest",
    "official",
    "potential",
    "recent",
    "research",
    "signal",
    "signals",
    "target",
    "whether",
}
HIGH_QUALITY_NEWS_DOMAINS = {
    "apnews.com",
    "bloomberg.com",
    "cnbc.com",
    "ft.com",
    "nytimes.com",
    "reuters.com",
    "techcrunch.com",
    "theinformation.com",
    "wsj.com",
}
PROFESSIONAL_BUSINESS_DOMAINS = {
    "businesswire.com",
    "crunchbase.com",
    "forbes.com",
    "linkedin.com",
    "pitchbook.com",
    "prnewswire.com",
}
JOB_CAREER_DOMAINS = {
    "ashbyhq.com",
    "greenhouse.io",
    "lever.co",
    "workable.com",
}
COMMUNITY_FORUM_DOMAINS = {
    "discord.com",
    "news.ycombinator.com",
    "quora.com",
    "reddit.com",
    "stackoverflow.com",
}
PRIORITY_RANK = {"low": 1, "medium": 2, "high": 3}
QUALITY_RANK = {
    "unknown": 1,
    "community_forum": 2,
    "job_career": 3,
    "professional_business": 4,
    "high_quality_news": 5,
    "first_party_official": 6,
}


class TavilyResearchError(Exception):
    """Raised when external research cannot be completed."""


class MissingTavilyKeyError(TavilyResearchError):
    pass


class InvalidTargetURLError(TavilyResearchError):
    pass


class TavilySearchClient(Protocol):
    def search(self, query: str, **kwargs: Any) -> Awaitable[dict[str, Any]]: ...


@dataclass(frozen=True)
class SearchQuery:
    category: str
    query: str
    topic: str
    time_range: str | None = None


def _create_tavily_client(api_key: str) -> tuple[TavilySearchClient, httpx.AsyncClient]:
    """Create a Tavily client backed by macOS/system-trusted certificates."""
    from tavily import AsyncTavilyClient

    http_client = httpx.AsyncClient(
        base_url="https://api.tavily.com",
        verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT),
    )
    return AsyncTavilyClient(api_key=api_key, client=http_client), http_client


def _company_context(target_url: str) -> tuple[str, str]:
    candidate = target_url.strip()
    try:
        parsed = urlsplit(candidate)
        hostname = parsed.hostname
    except ValueError as exc:
        raise InvalidTargetURLError("Target URL is malformed.") from exc
    if parsed.scheme not in {"http", "https"} or not hostname:
        raise InvalidTargetURLError("Target URL must be an absolute http or https URL.")

    domain = hostname.lower().removeprefix("www.")
    label = domain.split(".")[0]
    company_name = re.sub(r"[-_]", " ", label).strip().title()
    if not company_name:
        raise InvalidTargetURLError("Target URL must include a company hostname.")
    return company_name, domain


def generate_queries(target_url: str) -> list[SearchQuery]:
    """Build focused searches from the company identity inferred from its URL."""
    company_name, domain = _company_context(target_url)
    company = f'"{company_name}" "{domain}"'
    return [
        SearchQuery("recent_company_news", f"{company} recent company news", "news", "year"),
        SearchQuery("funding_financing", f"{company} funding financing investment round", "news", "year"),
        SearchQuery("acquisitions", f"{company} acquisition acquired merger", "news", "year"),
        SearchQuery("partnerships", f"{company} partnership collaboration announced", "news", "year"),
        SearchQuery("product_launches", f"{company} product launch new product announced", "news", "year"),
        SearchQuery("leadership_changes", f"{company} executive leadership appointed CEO CTO", "news", "year"),
        SearchQuery("hiring_expansion", f"{company} hiring expansion new office jobs growth", "news", "year"),
        SearchQuery("competitors", f"{company} competitors alternatives market landscape", "general"),
        SearchQuery("technology_engineering", f"{company} engineering technology stack infrastructure jobs", "general"),
    ]


def _canonical_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    port = f":{parsed.port}" if parsed.port else ""
    path = parsed.path.rstrip("/") or "/"
    query = urlencode(
        sorted(
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMETERS
        )
    )
    return urlunsplit((parsed.scheme.lower(), host + port, path, query, ""))


def normalize_planned_query(
    query: str, company_name: str, company_domain: str
) -> str:
    """Convert planner prose/search syntax into a simple Tavily query."""
    normalized = re.sub(r"\bsite:\S+", " ", query, flags=re.IGNORECASE)
    normalized = re.sub(r"\b(?:OR|AND)\b", " ", normalized, flags=re.IGNORECASE)
    normalized = normalized.replace('"', " ").replace("'", " ")
    normalized = re.sub(r"[()]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    identity = f"{company_name} {company_domain}"
    if company_name.casefold() not in normalized.casefold() and company_domain.casefold() not in normalized.casefold():
        normalized = f"{identity} {normalized}".strip()
    return normalized


def _mentions_target_company(
    title: str,
    content: str,
    company_name: str,
    company_domain: str,
    result_url: str = "",
) -> bool:
    combined = f"{title}\n{content}"
    domain_pattern = re.compile(
        rf"(?<![\w.-])(?:www\.)?{re.escape(company_domain)}(?![\w.-])",
        re.IGNORECASE,
    )
    company_title_pattern = re.compile(
        rf"(?<![\w]){re.escape(company_name)}(?![\w])"
    )
    if company_name.casefold() == "ramp" and RAMP_DISAMBIGUATION_PATTERN.search(combined):
        return False
    result_domain = (urlsplit(result_url).hostname or "").lower().removeprefix("www.")
    is_official = result_domain == company_domain or result_domain.endswith(
        f".{company_domain}"
    )
    return bool(
        is_official or domain_pattern.search(combined) or company_title_pattern.search(title)
    )


def _intent_terms(
    search_query: PlanSearchQuery, company_name: str, company_domain: str
) -> set[str]:
    text = " ".join(
        (search_query.query, search_query.research_area, search_query.purpose)
    ).casefold()
    excluded = INTENT_STOP_WORDS | set(re.findall(r"[a-z0-9]+", company_name.casefold()))
    excluded.update(re.findall(r"[a-z0-9]+", company_domain.casefold()))
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text)
        if (len(token) >= 4 or token in {"ai", "api", "cx", "hr", "it"})
        and token not in excluded
    }


def _matches_search_intent(
    search_query: PlanSearchQuery,
    title: str,
    content: str,
    company_name: str,
    company_domain: str,
) -> bool:
    intent_terms = _intent_terms(search_query, company_name, company_domain)
    if not intent_terms:
        return True
    result_text = f"{title}\n{content}".casefold()
    return any(re.search(rf"\b{re.escape(term)}\w*\b", result_text) for term in intent_terms)


def _domain_brand_label(domain: str) -> str:
    labels = domain.split(".")
    if len(labels) < 2:
        return labels[0]
    if (
        len(labels) >= 3
        and len(labels[-1]) == 2
        and labels[-2] in {"ac", "co", "com", "gov", "net", "org"}
    ):
        return labels[-3]
    return labels[-2]


def _is_alternate_entity(
    title: str,
    content: str,
    result_domain: str,
    company_name: str,
    company_domain: str,
    company_context: str | None,
) -> bool:
    target_slug = re.sub(r"[^a-z0-9]", "", company_name.casefold())
    result_label = _domain_brand_label(result_domain)
    if not target_slug or not result_label.startswith(target_slug) or result_label == target_slug:
        return False

    combined = f"{title}\n{content}"
    domain_pattern = re.compile(
        rf"(?<![\w.-])(?:www\.)?{re.escape(company_domain)}(?![\w.-])",
        re.IGNORECASE,
    )
    if domain_pattern.search(combined):
        return False

    company_pattern = re.compile(
        rf"(?<![\w]){re.escape(company_name)}(?![\w])", re.IGNORECASE
    )
    context_overlap = len(
        _context_terms(company_context, company_name)
        & set(re.findall(r"[a-z0-9]+", combined.casefold()))
    )
    if len(company_pattern.findall(combined)) >= 3 and context_overlap >= 2:
        return False
    return True


def _context_terms(company_context: str | None, company_name: str) -> set[str]:
    if not company_context:
        return set()
    excluded = INTENT_STOP_WORDS | {
        "about",
        "their",
        "there",
        "these",
        "those",
        "which",
        "with",
    }
    excluded.update(re.findall(r"[a-z0-9]+", company_name.casefold()))
    return {
        token
        for token in re.findall(r"[a-z0-9]+", company_context.casefold())
        if len(token) >= 5 and token not in excluded
    }


def _matches_planned_company_identity(
    title: str,
    content: str,
    url: str,
    company_name: str,
    company_domain: str,
    company_context: str | None,
) -> bool:
    combined = f"{title}\n{content}"
    result_domain = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    if result_domain == company_domain or result_domain.endswith(f".{company_domain}"):
        return True
    if company_name.casefold() == "ramp":
        if RAMP_DISAMBIGUATION_PATTERN.search(combined):
            return False
        if RAMP_TRANSPORTATION_PATTERN.search(combined):
            return False
        if re.search(r"\bramp network\b", title, re.IGNORECASE):
            return False
    if _is_alternate_entity(
        title,
        content,
        result_domain,
        company_name,
        company_domain,
        company_context,
    ):
        return False

    domain_pattern = re.compile(
        rf"(?<![\w.-])(?:www\.)?{re.escape(company_domain)}(?![\w.-])",
        re.IGNORECASE,
    )
    if domain_pattern.search(combined):
        return True

    company_pattern = re.compile(
        rf"(?<![\w]){re.escape(company_name)}(?![\w])", re.IGNORECASE
    )
    if not company_pattern.search(title):
        return False
    repeated_identity = len(company_pattern.findall(combined)) >= 2
    business_context = bool(BUSINESS_CONTEXT_PATTERN.search(combined))
    context_overlap = len(
        _context_terms(company_context, company_name)
        & set(re.findall(r"[a-z0-9]+", combined.casefold()))
    )
    return repeated_identity or business_context or context_overlap >= 2


def _domain_matches(domain: str, candidates: set[str]) -> bool:
    return any(domain == candidate or domain.endswith(f".{candidate}") for candidate in candidates)


def _classify_source_quality(url: str, company_domain: str) -> SourceQuality:
    parsed = urlsplit(url)
    domain = (parsed.hostname or "").lower().removeprefix("www.")
    path = parsed.path.casefold()
    if domain == company_domain or domain.endswith(f".{company_domain}"):
        return "first_party_official"
    if _domain_matches(domain, HIGH_QUALITY_NEWS_DOMAINS):
        return "high_quality_news"
    if _domain_matches(domain, JOB_CAREER_DOMAINS) or any(
        marker in domain or marker in path for marker in ("careers", "jobs")
    ):
        return "job_career"
    if _domain_matches(domain, PROFESSIONAL_BUSINESS_DOMAINS):
        return "professional_business"
    if _domain_matches(domain, COMMUNITY_FORUM_DOMAINS) or any(
        marker in domain or marker in path for marker in ("community", "forum")
    ):
        return "community_forum"
    return "unknown"


def _matches_research_category(category: str, title: str, content: str) -> bool:
    if category == "recent_company_news":
        return True
    pattern = CATEGORY_PATTERNS.get(category)
    return pattern is not None and bool(pattern.search(f"{title}\n{content}"))


def _normalize_results(
    responses: list[tuple[SearchQuery, dict[str, Any]]],
    company_name: str,
    company_domain: str,
) -> list[ExternalEvidence]:
    evidence: list[ExternalEvidence] = []
    seen_urls: set[str] = set()
    for search_query, response in responses:
        for result in response.get("results", []):
            title = str(result.get("title") or "").strip()
            url = str(result.get("url") or "").strip()
            content = str(result.get("content") or "").strip()
            if not title or not url or not content:
                continue
            if not _mentions_target_company(title, content, company_name, company_domain):
                continue
            if not _matches_research_category(search_query.category, title, content):
                continue
            try:
                canonical_url = _canonical_url(url)
                result_domain = (urlsplit(url).hostname or "").lower().removeprefix("www.")
            except ValueError:
                continue
            if not result_domain or result_domain == company_domain or result_domain.endswith(
                f".{company_domain}"
            ):
                continue
            if canonical_url in seen_urls:
                continue
            seen_urls.add(canonical_url)
            publication_date = result.get("published_date")
            evidence.append(
                ExternalEvidence(
                    title=title,
                    url=url,
                    content=content,
                    publication_date=str(publication_date).strip() if publication_date else None,
                    research_category=search_query.category,
                )
            )
    return evidence


async def research_company_external(
    target_url: str,
    *,
    client: TavilySearchClient | None = None,
    client_factory: Callable[[str], TavilySearchClient] | None = None,
) -> ExternalResearchResult:
    """Collect and normalize focused Tavily evidence for one company."""
    company_name, company_domain = _company_context(target_url)
    owned_http_client: httpx.AsyncClient | None = None
    if client is None:
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            raise MissingTavilyKeyError("TAVILY_API_KEY is not configured.")
        if client_factory is None:
            client, owned_http_client = _create_tavily_client(api_key)
        else:
            client = client_factory(api_key)

    responses: list[tuple[SearchQuery, dict[str, Any]]] = []
    try:
        for query in generate_queries(target_url):
            options: dict[str, Any] = {
                "search_depth": "basic",
                "topic": query.topic,
                "max_results": MAX_RESULTS_PER_QUERY,
                "include_answer": False,
                "include_raw_content": False,
                "exclude_domains": [company_domain],
            }
            if query.time_range:
                options["time_range"] = query.time_range
            response = await client.search(query.query, **options)
            responses.append((query, response))
    except Exception as exc:
        logger.exception(
            "Tavily search failed for category=%s company_domain=%s",
            query.category,
            company_domain,
        )
        raise TavilyResearchError("Tavily external research request failed.") from exc
    finally:
        if owned_http_client is not None:
            await owned_http_client.aclose()

    return ExternalResearchResult(
        target_url=target_url,
        company_name=company_name,
        evidence=_normalize_results(responses, company_name, company_domain),
    )


def _planned_evidence_rank(evidence: PlannedExternalEvidence) -> tuple[int, int, int]:
    return (
        PRIORITY_RANK[evidence.priority],
        int(evidence.intelligence_type == "seller_specific"),
        QUALITY_RANK[evidence.source_quality],
    )


def _normalize_planned_results(
    responses: list[tuple[PlanSearchQuery, str, dict[str, Any]]],
    company_name: str,
    company_domain: str,
    company_context: str | None = None,
) -> list[PlannedExternalEvidence]:
    evidence_by_url: dict[str, PlannedExternalEvidence] = {}
    for search_query, _, response in responses:
        for result in response.get("results", []):
            title = str(result.get("title") or "").strip()
            url = str(result.get("url") or "").strip()
            content = str(result.get("content") or "").strip()
            if not title or not url or not content:
                continue
            try:
                canonical_url = _canonical_url(url)
                result_domain = (urlsplit(url).hostname or "").lower().removeprefix(
                    "www."
                )
            except ValueError:
                continue
            if not result_domain:
                continue
            if not _matches_planned_company_identity(
                title,
                content,
                url,
                company_name,
                company_domain,
                company_context,
            ):
                continue
            if not _matches_search_intent(
                search_query, title, content, company_name, company_domain
            ):
                continue

            publication_date = result.get("published_date")
            candidate = PlannedExternalEvidence(
                title=title,
                url=url,
                content=content,
                publication_date=(
                    str(publication_date).strip() if publication_date else None
                ),
                research_category=search_query.research_area,
                research_area=search_query.research_area,
                search_purpose=search_query.purpose,
                intelligence_type=search_query.intelligence_type,
                priority=search_query.priority,
                source_quality=_classify_source_quality(url, company_domain),
            )
            existing = evidence_by_url.get(canonical_url)
            if existing is None or _planned_evidence_rank(candidate) > _planned_evidence_rank(
                existing
            ):
                evidence_by_url[canonical_url] = candidate
    return list(evidence_by_url.values())


async def research_company_from_plan(
    target_url: str,
    plan: ResearchPlan,
    *,
    company_context: str | None = None,
    client: TavilySearchClient | None = None,
    client_factory: Callable[[str], TavilySearchClient] | None = None,
) -> PlannedExternalResearchResult:
    """Execute only the bounded, normalized searches supplied by a ResearchPlan."""
    company_name, company_domain = _company_context(target_url)
    owned_http_client: httpx.AsyncClient | None = None
    if client is None:
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            raise MissingTavilyKeyError("TAVILY_API_KEY is not configured.")
        if client_factory is None:
            client, owned_http_client = _create_tavily_client(api_key)
        else:
            client = client_factory(api_key)

    responses: list[tuple[PlanSearchQuery, str, dict[str, Any]]] = []
    try:
        for search_query in plan.search_queries[:20]:
            tavily_query = normalize_planned_query(
                search_query.query, company_name, company_domain
            )
            response = await client.search(
                tavily_query,
                search_depth="basic",
                topic="general",
                max_results=MAX_RESULTS_PER_QUERY,
                include_answer=False,
                include_raw_content=False,
            )
            responses.append((search_query, tavily_query, response))
    except Exception as exc:
        logger.exception(
            "Planned Tavily search failed for research_area=%s company_domain=%s",
            search_query.research_area,
            company_domain,
        )
        raise TavilyResearchError("Tavily external research request failed.") from exc
    finally:
        if owned_http_client is not None:
            await owned_http_client.aclose()

    return PlannedExternalResearchResult(
        target_url=target_url,
        company_name=company_name,
        plan=plan,
        evidence=_normalize_planned_results(
            responses, company_name, company_domain, company_context
        ),
    )

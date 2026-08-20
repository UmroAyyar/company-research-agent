import os
import re
from urllib.parse import urlsplit

from openai import AsyncOpenAI, OpenAIError
from pydantic import ValidationError

from backend.models import ResearchPlan

DEFAULT_PLANNER_MODEL = "gpt-5-mini"

PLANNER_INSTRUCTIONS = """
You are a sales research planner. Given only a target company URL and a seller's
offering, create a bounded ResearchPlan describing what future web research
should investigate to assess whether and how the seller could sell that offering
into the target company.

Planning rules:
- This is planning, not factual company research. Do not claim that the target
  has any pain, technology, initiative, employee, event, or organizational
  structure. Express these only as hypotheses or signals to investigate.
- Do not invent named people, customers, technologies, funding, or events.
- Distinguish who buys the target company's product from who inside the target
  company might buy the seller's product. target_roles must contain only likely
  internal buying-committee functions for the seller's offering.
- Use the seller offering to identify relevant departments, internal buyer roles,
  pain signals, hiring, technologies, initiatives, and potential buying triggers.
- Include baseline intelligence for company description, funding, major growth
  or expansion, acquisitions, major product launches, and important leadership
  changes.
- Give seller_specific research greater emphasis than baseline research.
- Produce 12 to 20 focused, high-value searches. Every query must identify the
  target company by company name and/or domain and must be useful for its stated
  research area and purpose.
- Do not produce generic searches that omit the target company.
- Keep hypotheses framed as questions or possibilities to validate, not facts.
""".strip()


class PlannerError(Exception):
    """Raised when a structured research plan cannot be completed."""


class MissingPlannerOpenAIKeyError(PlannerError):
    pass


class InvalidPlannerInputError(PlannerError):
    pass


def _company_identity(target_url: str) -> tuple[str, str]:
    try:
        parsed = urlsplit(target_url.strip())
        hostname = parsed.hostname
    except ValueError as exc:
        raise InvalidPlannerInputError("Target URL is malformed.") from exc
    if parsed.scheme not in {"http", "https"} or not hostname:
        raise InvalidPlannerInputError(
            "Target URL must be an absolute http or https URL."
        )
    domain = hostname.lower().removeprefix("www.")
    company_name = re.sub(r"[-_]", " ", domain.split(".")[0]).strip().title()
    if not company_name:
        raise InvalidPlannerInputError("Target URL must include a company hostname.")
    return company_name, domain


def _build_planner_input(
    target_url: str, company_name: str, company_domain: str, seller_offering: str
) -> str:
    return f"""Target URL: {target_url}
Inferred company name: {company_name}
Target domain: {company_domain}
Seller offering: {seller_offering}

Create a research plan only. No company evidence has been collected at this stage.
"""


def _validate_plan(plan: ResearchPlan, company_name: str, company_domain: str) -> None:
    seller_specific = sum(
        query.intelligence_type == "seller_specific" for query in plan.search_queries
    )
    baseline = len(plan.search_queries) - seller_specific
    if baseline == 0 or seller_specific <= baseline:
        raise PlannerError(
            "OpenAI returned a plan without sufficient seller-specific emphasis."
        )
    company_signals = (company_name.casefold(), company_domain.casefold())
    if any(
        not any(signal in query.query.casefold() for signal in company_signals)
        for query in plan.search_queries
    ):
        raise PlannerError("OpenAI returned a search query without the target company.")


async def create_research_plan(
    target_url: str,
    seller_offering: str,
    *,
    client: AsyncOpenAI | None = None,
    model: str = DEFAULT_PLANNER_MODEL,
) -> ResearchPlan:
    """Create a seller-aware plan without performing any research searches."""
    company_name, company_domain = _company_identity(target_url)
    if not seller_offering.strip():
        raise InvalidPlannerInputError("Seller offering must not be empty.")
    if client is None:
        if not os.getenv("OPENAI_API_KEY"):
            raise MissingPlannerOpenAIKeyError("OPENAI_API_KEY is not configured.")
        client = AsyncOpenAI()

    try:
        response = await client.responses.parse(
            model=model,
            instructions=PLANNER_INSTRUCTIONS,
            input=_build_planner_input(
                target_url, company_name, company_domain, seller_offering
            ),
            store=False,
            text_format=ResearchPlan,
        )
    except (OpenAIError, ValidationError) as exc:
        raise PlannerError("OpenAI research planning request failed.") from exc

    parsed_plan = response.output_parsed
    if parsed_plan is None:
        raise PlannerError("OpenAI did not return a structured research plan.")
    try:
        plan = ResearchPlan.model_validate(parsed_plan)
    except ValidationError as exc:
        raise PlannerError("OpenAI returned an invalid research plan.") from exc

    plan.company_name = company_name
    _validate_plan(plan, company_name, company_domain)
    return plan

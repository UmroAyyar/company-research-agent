from typing import Literal

from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    target_url: str
    seller_offering: str


class WebsiteExtractionRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class WebsiteExtractionResult(BaseModel):
    source_url: str
    final_url: str
    title: str | None = None
    description: str | None = None
    language: str | None = None
    content: str
    content_length: int
    truncated: bool
    http_status: int
    content_type: str


class ExternalResearchRequest(BaseModel):
    target_url: str = Field(min_length=1, max_length=2048)


class ExternalEvidence(BaseModel):
    title: str
    url: str
    source_type: Literal["external"] = "external"
    content: str
    publication_date: str | None = None
    research_category: str


class ExternalResearchResult(BaseModel):
    target_url: str
    company_name: str
    evidence: list[ExternalEvidence]


ResearchPriority = Literal["high", "medium", "low"]
IntelligenceType = Literal["baseline", "seller_specific"]


class PlanResearchArea(BaseModel):
    name: str
    intelligence_type: IntelligenceType
    purpose: str
    priority: ResearchPriority


class PlanTargetRole(BaseModel):
    role: str
    buying_role: Literal[
        "economic_buyer",
        "champion",
        "technical_evaluator",
        "end_user",
        "potential_blocker",
    ]
    reason_to_investigate: str


class PlanSearchQuery(BaseModel):
    query: str
    research_area: str
    purpose: str
    priority: ResearchPriority
    intelligence_type: IntelligenceType


class ResearchPlan(BaseModel):
    company_name: str
    seller_offering_summary: str
    research_objective: str
    priority_research_areas: list[PlanResearchArea]
    target_roles: list[PlanTargetRole]
    pain_hypotheses: list[str]
    trigger_hypotheses: list[str]
    technology_signals_to_find: list[str]
    search_queries: list[PlanSearchQuery] = Field(min_length=12, max_length=20)


SourceQuality = Literal[
    "first_party_official",
    "high_quality_news",
    "professional_business",
    "job_career",
    "community_forum",
    "unknown",
]


class PlannedExternalEvidence(ExternalEvidence):
    research_area: str
    search_purpose: str
    intelligence_type: IntelligenceType
    priority: ResearchPriority
    source_quality: SourceQuality


class PlannedExternalResearchResult(BaseModel):
    target_url: str
    company_name: str
    plan: ResearchPlan
    evidence: list[PlannedExternalEvidence]


class Source(BaseModel):
    id: str
    title: str
    url: str
    source_type: Literal["first_party", "external"]
    context: str | None = None


class FactualItem(BaseModel):
    text: str
    source_ids: list[str]


class InferredItem(BaseModel):
    text: str
    rationale: str
    supporting_source_ids: list[str]


class CompanySnapshot(BaseModel):
    description: FactualItem
    industry: FactualItem
    headquarters: FactualItem | None = None
    business_model: FactualItem
    company_size: FactualItem | None = None


class WhatTheySell(BaseModel):
    products_and_services: list[FactualItem]
    categories: list[FactualItem]
    positioning: FactualItem


class ICPCustomers(BaseModel):
    target_customers: list[FactualItem]
    company_sizes: list[FactualItem]
    industries: list[FactualItem]
    customer_segments: list[FactualItem]
    customer_examples: list[FactualItem]


class RecentSignal(BaseModel):
    title: str
    category: str
    date: str | None = None
    detail: FactualItem


class Competitor(BaseModel):
    name: str
    relevance: FactualItem


class TechnologySignal(BaseModel):
    technology: str
    context: FactualItem


class WhyNowItem(BaseModel):
    trigger: FactualItem
    relevance: InferredItem


class BuyingCommitteeMember(BaseModel):
    role: str
    buying_role: Literal[
        "economic_buyer",
        "champion",
        "technical_evaluator",
        "end_user",
        "potential_blocker",
    ]
    why_they_care: InferredItem


class DiscoveryQuestion(BaseModel):
    question: str
    purpose: str


class ConversationAngle(BaseModel):
    topic: str
    rationale: InferredItem


class ResearchReport(BaseModel):
    target_url: str
    seller_offering: str
    company_name: str
    company_snapshot: CompanySnapshot
    what_they_sell: WhatTheySell
    icp_and_customers: ICPCustomers
    recent_signals: list[RecentSignal]
    competitors: list[Competitor]
    technology_signals: list[TechnologySignal]
    strategic_priorities: list[InferredItem]
    likely_pain_points: list[InferredItem]
    why_now: list[WhyNowItem]
    fit_hypotheses: list[InferredItem]
    likely_objections: list[InferredItem]
    buying_committee: list[BuyingCommitteeMember]
    discovery_questions: list[DiscoveryQuestion]
    conversation_angles: list[ConversationAngle]
    sources: list[Source]

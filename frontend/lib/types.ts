export type ResearchStatus = "idle" | "researching" | "success" | "error";

export type SourceType = "first_party" | "external";

export interface Source {
  id: string;
  title: string;
  url: string;
  source_type: SourceType;
  context: string | null;
}

export interface FactualItem {
  text: string;
  source_ids: string[];
}

export interface InferredItem {
  text: string;
  rationale: string;
  supporting_source_ids: string[];
}

export interface CompanySnapshot {
  description: FactualItem;
  industry: FactualItem;
  headquarters: FactualItem | null;
  business_model: FactualItem;
  company_size: FactualItem | null;
}

export interface WhatTheySell {
  products_and_services: FactualItem[];
  categories: FactualItem[];
  positioning: FactualItem;
}

export interface ICPCustomers {
  target_customers: FactualItem[];
  company_sizes: FactualItem[];
  industries: FactualItem[];
  customer_segments: FactualItem[];
  customer_examples: FactualItem[];
}

export interface RecentSignal {
  title: string;
  category: string;
  date: string | null;
  detail: FactualItem;
}

export interface Competitor {
  name: string;
  relevance: FactualItem;
}

export interface TechnologySignal {
  technology: string;
  context: FactualItem;
}

export interface WhyNowItem {
  trigger: FactualItem;
  relevance: InferredItem;
}

export type BuyingRole =
  | "economic_buyer"
  | "champion"
  | "technical_evaluator"
  | "end_user"
  | "potential_blocker";

export interface BuyingCommitteeMember {
  role: string;
  buying_role: BuyingRole;
  why_they_care: InferredItem;
}

export interface DiscoveryQuestion {
  question: string;
  purpose: string;
}

export interface ConversationAngle {
  topic: string;
  rationale: InferredItem;
}

export interface ResearchReport {
  target_url: string;
  seller_offering: string;
  company_name: string;
  company_snapshot: CompanySnapshot;
  what_they_sell: WhatTheySell;
  icp_and_customers: ICPCustomers;
  recent_signals: RecentSignal[];
  competitors: Competitor[];
  technology_signals: TechnologySignal[];
  strategic_priorities: InferredItem[];
  likely_pain_points: InferredItem[];
  why_now: WhyNowItem[];
  fit_hypotheses: InferredItem[];
  likely_objections: InferredItem[];
  buying_committee: BuyingCommitteeMember[];
  discovery_questions: DiscoveryQuestion[];
  conversation_angles: ConversationAngle[];
  sources: Source[];
}

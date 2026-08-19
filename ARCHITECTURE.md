# Company Research Agent — Architecture

## System Overview

The application has five primary components:

1. Next.js frontend
2. FastAPI backend
3. Research layer
4. OpenAI reasoning layer
5. Supabase persistence layer

The frontend should not communicate directly with Tavily, OpenAI, or Supabase.

External API keys must remain on the backend.

---

## High-Level Flow

User enters:

- Target company URL
- Description of what they sell

Flow:

Next.js Frontend
→ FastAPI Backend
→ Website Research + Tavily Research
→ Evidence Collection
→ OpenAI Analysis
→ Structured Report
→ Supabase
→ FastAPI Response
→ Next.js Report View

PDF export is generated from the completed structured report.

---

## Frontend

Technology:

- Next.js
- TypeScript
- Tailwind CSS

Responsibilities:

- Display research form
- Collect target URL
- Collect seller offering
- Validate basic input
- Send research request to FastAPI
- Display loading state
- Display errors
- Render completed report
- Display sources
- Allow previous reports to be opened
- Provide PDF download action

The frontend should not contain research or LLM logic.

---

## Backend

Technology:

- Python
- FastAPI

Responsibilities:

- Validate requests
- Orchestrate research
- Call company website research
- Call Tavily
- Prepare evidence for OpenAI
- Call OpenAI
- Validate structured AI output
- Save completed reports
- Retrieve saved reports
- Generate PDF exports
- Return responses to frontend

---

## Research Layer

The research layer has two primary sources.

### Company Website

Collect relevant first-party information from the target company's public website.

Potential pages include:

- Homepage
- About
- Products
- Solutions
- Customers
- Case studies
- Integrations
- Pricing
- Careers

Website research should return cleaned text and source metadata.

### Tavily

Use Tavily for external web research.

Research categories may include:

- Company news
- Funding
- Acquisitions
- Partnerships
- Product launches
- Hiring
- Expansion
- Leadership changes
- Competitors
- Technology signals

Tavily results should preserve source URLs and useful metadata.

---

## Evidence Layer

Research results should be normalized before being sent to OpenAI.

Each evidence item should ideally contain:

- Source title
- Source URL
- Source type
- Relevant content
- Publication date when available

The system should:

- Remove obvious duplicates
- Remove irrelevant results
- Preserve source attribution
- Distinguish first-party and external sources

---

## OpenAI Layer

OpenAI is responsible for reasoning over collected evidence.

Inputs should include:

- Seller offering
- Target company information
- First-party evidence
- External evidence

OpenAI should produce structured output matching the application's report schema.

OpenAI should not be relied upon to independently retrieve company facts.

The model should clearly distinguish:

- Evidence-supported facts
- AI-generated inferences

---

## Structured Report

The backend should define the report structure using Pydantic models.

The structured report should contain fields corresponding to the sections defined in WEEK_01.md.

The frontend should render this structured data rather than parsing arbitrary AI-generated prose.

---

## Database

Technology:

- Supabase Postgres

For Week 1, keep persistence simple.

A report record should contain at least:

- id
- target_url
- seller_offering
- company_name
- report_json
- created_at

The complete structured report can initially be stored as JSON.

Avoid unnecessary database complexity.

---

## PDF Export

Generate PDFs from completed structured report data.

The PDF should:

- Be readable
- Include the company name
- Include the seller context
- Include major report sections
- Include sources

The generated PDF does not need to be permanently stored.

---

## API Design

Initial endpoints may include:

### Health Check

GET /health

Used to confirm that the backend is running.

### Generate Research

POST /research

Input:

- target_url
- seller_offering

Output:

- Structured research report

### Saved Reports

GET /reports

Returns saved reports.

### Individual Report

GET /reports/{report_id}

Returns a previously saved report.

### PDF Export

GET /reports/{report_id}/pdf

Returns a generated PDF.

Exact endpoint design may evolve during implementation.

---

## Secrets and Environment Variables

API keys and secrets must never be hard-coded or committed to Git.

Expected secrets may include:

- OPENAI_API_KEY
- TAVILY_API_KEY
- SUPABASE_URL
- SUPABASE_KEY

Use environment variables.

Local secrets should be stored in a local environment file that is excluded from Git.

---

## Engineering Principles

1. Prefer simple implementations.
2. Do not introduce infrastructure without a current need.
3. Keep frontend and backend responsibilities separate.
4. Keep research providers modular.
5. Validate external inputs and AI outputs.
6. Preserve source attribution throughout the pipeline.
7. Fail gracefully when external services fail.
8. Never expose secret API keys to the browser.
9. Avoid premature optimization.
10. Build the simplest version that satisfies WEEK_01.md.
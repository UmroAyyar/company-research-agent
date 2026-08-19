# Company Research Agent

## Product Goal

Build a sales research tool that turns a target company URL and a description of what the user sells into an evidence-backed account research brief.

The tool should help AEs, SDRs, Solutions Engineers, founders, and other sellers reduce the time required to research a company before outreach or a meeting.

## Core User Experience

The user provides two inputs:

1. Target company URL
2. A plain-English description of what they sell

Example:

Target company:
https://ramp.com

What I sell:
AI-powered customer support software for B2B SaaS companies.

The system researches the target company and generates a sales research report tailored to the seller's offering.

## Report

The report should contain:

### Company Intelligence
- Company snapshot
- What the company sells
- ICP and customers
- Recent company signals
- Competitors
- Technology stack / technology signals

### Opportunity Intelligence
- Strategic priorities
- Likely pain points
- Why the seller's offering might matter
- Fit and use-case hypotheses
- Relevant trigger events
- Likely objections

### Sales Intelligence
- Likely buying committee
- Relevant personas and why they care
- Discovery questions
- Recommended conversation angles

### Evidence
- Sources supporting factual claims

The system should clearly distinguish factual information from AI-generated inference.

## Research Architecture

The system will use:

- Direct company website research for first-party information
- Tavily for external web research
- OpenAI for reasoning and structured report generation

Tavily retrieves evidence.

OpenAI reasons over that evidence.

## Product Principles

1. Evidence before inference.
2. Do not invent company facts.
3. Clearly identify inferred insights.
4. Tailor sales intelligence to whatever the user says they sell.
5. Keep the interface simple.
6. Optimize for useful sales research rather than maximum information.
7. Every important factual claim should be traceable to a source.

## MVP

The MVP should support:

- Entering a target company URL
- Entering what the user sells
- Running company research
- Generating a structured report
- Displaying the report in a web interface
- Saving generated reports
- Reopening previous reports
- Downloading a report as a PDF

## Technology

Frontend:
- Next.js
- TypeScript
- Tailwind CSS

Backend:
- Python
- FastAPI

Research:
- Direct website extraction
- Tavily Search API

AI:
- OpenAI API

Database:
- Supabase Postgres

## Out of Scope for Week 1

Do not build:

- Authentication
- Payments
- Subscriptions
- Organizations
- CRM integrations
- Browser extensions
- LinkedIn scraping
- Background monitoring
- Autonomous multi-agent systems
- Vector databases
- Complex RAG infrastructure
- Multiple LLM providers
- Enterprise permissions

The priority is to ship a simple, useful, working product.
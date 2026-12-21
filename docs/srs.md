# Software Requirements Specification (SRS)

## Local “What Can I Do Today?” Guide

**Version:** 1.1 (MVP)  
**Date:** 22 December 2026  
**Status:** Draft for implementation

## 1. Introduction

### 1.1 Purpose
This SRS defines a mobile-friendly application that recommends nearby activities based on user constraints and creates a short itinerary from current place data, with conversational continuity across revisions.

### 1.2 Scope
The MVP serves one selected city or campus area. A React frontend calls a FastAPI backend. The backend retrieves candidates from Google Places API (New), uses an LLM to rank and explain suitable options, and uses PostgreSQL for application data and conversation context. It does not book activities or guarantee availability.

### 1.3 Definitions
- **Candidate:** place retrieved from an external provider for the current request.
- **Plan:** ordered candidates with suggested durations and explanations.
- **Grounded recommendation:** recommendation whose place ID belongs to the current candidate set.
- **Conversation:** a sequence of user and assistant turns identified by an opaque UUID.

## 2. Overall description

### 2.1 User classes
- **Visitor:** discovers and plans without a registered account.
- **Operator/developer:** configures credentials, limits, prompts, retention, and monitoring.

### 2.2 Environment and dependencies
- Frontend: React with TypeScript, built with Vite, served in current desktop/mobile browsers.
- Backend: Python FastAPI, Pydantic schemas, SQLAlchemy ORM, Alembic migrations.
- Database: PostgreSQL.
- External services: Google Places API (New) and selected LLM API with structured output support.
- Deployment uses HTTPS; provider credentials stay server-side.

### 2.3 Constraints
Google Maps Platform terms, attribution, field masks, storage, and map display rules apply. Do not scrape Google Maps or treat its data as an unrestricted persistent directory. Provider services can fail or return incomplete data. LLM output must be validated and cannot introduce unreturned listings. PostgreSQL is the MVP persistence layer; a separate vector database is not required.

## 3. System architecture

```text
React + TypeScript frontend
          | HTTPS JSON
FastAPI backend
  |-- Pydantic validation and API routes
  |-- Places provider adapter -> Google Places API (New)
  |-- Planner/context service -> LLM API
  |-- SQLAlchemy repositories -> PostgreSQL
  `-- attribution, grounding checks, rate limits
```

## 4. Functional requirements

- **FR-1 Location:** Allow manual locality entry or current device location after explicit user action. Manual entry remains available if permission is denied.
- **FR-2 Preferences:** Collect available time, budget and currency, interests, group size, indoor/outdoor preference, and optional accessibility needs. Validate required fields and explain errors.
- **FR-3 Place retrieval:** FastAPI queries Places API (New) by location/category or text, requests only required fields, limits results, and retains attribution metadata.
- **FR-4 Plan generation:** Backend sends constraints, bounded relevant conversation context, and current candidates to the LLM. Require a defined response schema and candidate place IDs.
- **FR-5 Validation:** Reject or repair unknown IDs, malformed fields, invalid durations, or unsupported factual claims. Use deterministic ranking or return a clear retryable error on failure.
- **FR-6 Results:** React displays the ordered plan and available place details (name, address, rating, price indicator, hours, links). Mark estimates and missing details; display required attribution.
- **FR-7 Revision:** Visitor can revise constraints or refer to a previous plan in the same conversation. Backend uses relevant prior turns while honoring the current request.
- **FR-8 Conversation creation:** Backend creates an opaque conversation UUID when none is supplied and returns it to the client.
- **FR-9 Context management:** Backend loads a bounded number of recent turns and a compact summary from PostgreSQL. Older turns are summarized; the entire history is not sent on every request.
- **FR-10 History clearing:** Visitor can start a new conversation and request deletion of the current conversation’s stored messages, summary, and plans, subject to defined operational backup retention.
- **FR-11 Low coverage:** Explain when few candidates fit and offer widening the radius or changing preferences.
- **FR-12 Provider errors:** Show a clear retryable message; never present fabricated place details.
- **FR-13 Feedback:** Let visitors mark a plan useful/not useful without requiring an account or unnecessary personal data.

## 5. External interface requirements

### 5.1 React user interface
Responsive mobile/desktop layout; labeled form, validation, location consent, result list and optional permitted map, conversation-aware revision, new/clear conversation control, and loading/empty/partial/error states. Core controls support keyboard navigation, visible focus, readable contrast, and screen-reader labels.

### 5.2 FastAPI endpoints (illustrative)
- `POST /api/v1/plans`: create or continue conversation, retrieve current candidates, generate and validate plan, persist turn and result.
- `GET /api/v1/conversations/{conversation_id}`: retrieve permitted recent history/plan summaries.
- `DELETE /api/v1/conversations/{conversation_id}`: delete user-associated conversation records.
- `POST /api/v1/feedback`: submit useful/not-useful feedback.

FastAPI shall publish OpenAPI documentation. Request and response types shall be defined with Pydantic; frontend types should be generated or kept aligned with the OpenAPI schema. Candidate data is fetched by the backend and should not be trusted merely because the browser submits it.

## 6. Persistence and context requirements

### 6.1 PostgreSQL decision
PostgreSQL is sufficient for the MVP. Conversation continuity is chronological: retrieve recent turns by conversation ID and use a running summary for older context. A vector database does not improve this basic use case enough to justify additional infrastructure.

### 6.2 Suggested tables
- `conversations`: UUID primary key, created/updated timestamps, summary text, optional expiry timestamp.
- `messages`: UUID primary key, conversation foreign key, role, content JSONB, created timestamp, metadata JSONB; index `(conversation_id, created_at)`.
- `plans`: UUID primary key, conversation foreign key, request/preferences JSONB, validated plan JSONB, created timestamp.
- `feedback`: UUID primary key, plan foreign key, rating, created timestamp.

Do not persist full Google Places responses by default. Store only what is permitted and needed. Avoid sensitive data in logs.

### 6.3 Context assembly
For each LLM call, provide system instructions, current request and preferences, a compact conversation summary, and a configurable recent-turn window (initially 6–10 messages, subject to model token limits). Summarize older turns periodically. Explicit current user constraints override inferred or older preferences. The app should disclose conversation retention and provide a clear-history action. Use an opaque random conversation UUID; do not claim it authenticates ownership. Add access controls before exposing conversation retrieval/deletion publicly.

### 6.4 Vector search evolution
Do not add vector search to the MVP. If later evaluation shows a need to semantically retrieve relevant facts from a large corpus or long conversation archive, assess PostgreSQL `pgvector` first. It can keep vectors alongside relational data. A separate vector service is justified only by demonstrated scale or operational needs. Confirm provider terms before embedding or retaining Google-derived content.

## 7. Data requirements

- **Plan request:** optional `conversation_id`, optional user message, `location`, `radius_m`, `available_minutes`, `budget_amount`, `currency`, `interests[]`, `group_size`, `setting`, `accessibility_needs[]`, `locale`.
- **Candidate:** `place_id`, `name`, `types[]`, `location`, `address`, optional `rating`, `price_level`, `opening_hours`, `website_uri`, `maps_uri`, and source/attribution metadata.
- **Plan:** `summary`, ordered stops with candidate ID, explanation, suggested duration, optional estimated cost, assumptions, caveats, and source links.
- **Handling:** Process only fields needed for the request. Follow current provider storage/caching terms. Label derived estimates and separate them from provider facts.

## 8. Non-functional requirements

- **Security:** HTTPS in deployment; provider keys restricted and server-side; validate request sizes and rate-limit. Apply access protections to conversation APIs; an unguessable UUID alone is not user authentication.
- **Privacy:** Explain location and conversation use; avoid retaining precise coordinates beyond request handling. Define message retention and deletion behavior. Exclude secrets and unnecessary precise location from logs.
- **Performance:** Target p95 plan response under 10 seconds in normal upstream conditions; communicate progress and support retry.
- **Reliability:** Fail gracefully on provider outage; never return unvalidated LLM output as a plan.
- **Accessibility:** Core journeys usable with keyboard and screen reader; status not conveyed by color alone.
- **Maintainability:** Separate React UI/API client and FastAPI routes, provider adapters, planner, schemas, and database repositories. Use migrations for schema changes.
- **Cost control:** Bound Places results and LLM context/tokens; monitor usage; support configurable quotas and spend alerts.
- **Localization:** Support configured locale and currency; do not assume price data is available or comparable.

## 9. Acceptance criteria

1. Manual locality search works without location permission.
2. Every plan stop references a candidate returned for that request.
3. Missing price or hours are marked unavailable, never invented.
4. Budget, time, and interests are reflected in the generated plan.
5. A follow-up revision can use relevant prior context from the same conversation.
6. Current explicit constraints take precedence over older preferences.
7. Conversation context is bounded; the full history is not sent indefinitely.
8. User can start a new conversation and request history deletion.
9. Provider failure shows retry and no fabricated listings.
10. Required Google attribution is visible.
11. Provider keys do not appear in frontend assets or browser responses.
12. Core form and results are keyboard-operable.
13. Low-result search offers a useful adjustment.
14. Pilot meets grounding and quality targets in the implementation plan.

## 10. Open decisions

Initial locality/radius; LLM provider/model; launch currency/languages/accessibility categories; map versus list with Google Maps links; hosting and CORS configuration; analytics; conversation retention/expiry; budget ceiling; whether user accounts will be added; and future event data source.

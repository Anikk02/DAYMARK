# Local “What Can I Do Today?” Guide — Implementation Plan

**Version:** 1.1 (MVP)  
**Date:** 22 December 2026

## 1. Product goal

Help a person discover nearby activities that fit their available time, budget, interests, and travel limit, then assemble a practical plan using current place information.

### MVP assumptions
- Launch in one city or campus area.
- Mobile-friendly React web app.
- FastAPI backend with PostgreSQL.
- Google Places API (New) supplies place data. Events are out of scope initially.
- Users can enter an area manually; browser location is optional and consent-based.
- LLM recommendations are grounded in place candidates returned by the backend.
- No account required; use an anonymous session identifier if conversational continuity is enabled.

## 2. Scope

**Included:** location and radius, preferences (time, budget, interests, group size, indoor/outdoor, optional accessibility), place search, AI-generated shortlist and itinerary, results list (map optional), links and attribution, plan revision, and lightweight feedback.

**Excluded:** reservations, payments, social feeds, event ticketing, guaranteed routing/availability, scraping Google Maps, and a persistent copied directory of Google place content.

## 3. Recommended architecture

```text
what_can_i_do/
├── backend/                 # Python, FastAPI, SQLAlchemy, Alembic
│   ├── app/
│   │   ├── api/              # HTTP routes and request/response schemas
│   │   ├── services/         # planner orchestration and business rules
│   │   ├── providers/        # Google Places and LLM adapters
│   │   ├── db/               # SQLAlchemy models and session setup
│   │   └── main.py
│   ├── migrations/
│   ├── tests/
│   ├── pyproject.toml
│   └── .env.example
├── frontend/                # React + TypeScript + Vite
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── api/              # typed FastAPI client
│   │   └── App.tsx
│   ├── package.json
│   └── .env.example
├── docs/
├── compose.yaml             # local PostgreSQL and app services (optional)
└── README.md
```

The React client calls FastAPI over HTTPS. FastAPI owns validation, rate limits, provider integrations, prompt orchestration, and persistence. PostgreSQL stores application-owned data and conversation state. Google Places and LLM credentials remain server-side.

### Service flow
1. React submits preferences and an optional conversation/session ID.
2. FastAPI validates the request and searches Places using a field mask and bounded result count.
3. FastAPI loads the recent conversation turns and a compact conversation summary from PostgreSQL.
4. The planner receives current user preferences, relevant conversation context, and current place candidates.
5. The LLM returns structured JSON; FastAPI validates every place ID against the current candidate set.
6. FastAPI stores the user turn, assistant plan, and updated summary in PostgreSQL; React renders the plan with required attribution.

## 4. Conversation context: PostgreSQL or vector database?

**Recommendation: use PostgreSQL only for the MVP. Do not add a separate vector database yet.** Conversation continuity is mostly chronological and exact: fetch the most recent turns and a running summary by `session_id`. Store structured preferences and plans in regular columns/JSONB. A vector search is not needed just to pass earlier plans back to the LLM.

Suggested tables:
- `conversations`: UUID `id`, created/updated timestamps, optional expiry, and `summary` text.
- `messages`: UUID `id`, `conversation_id`, role, content JSONB, created timestamp, and optional metadata. Index `(conversation_id, created_at)`.
- `plans`: UUID `id`, `conversation_id`, request/preferences JSONB, validated response JSONB, created timestamp. Persist only data allowed by provider terms; avoid storing full Places responses by default.
- `feedback`: UUID `id`, plan ID, rating, created timestamp.

For each turn, send the LLM a compact instruction/context block, the latest few user/assistant turns (for example 6–10 messages, subject to token limits), and the current request. Periodically refresh a concise summary and retain explicit user preferences only when useful and disclosed. Keep the context bounded; never send all historical turns indefinitely. Use a random anonymous session ID stored client-side if the user wants continuity, with a clear “new conversation/clear history” control and retention/expiry policy.

Consider PostgreSQL `pgvector` later only if a real use case appears, such as semantic retrieval across many saved conversations or a large local guide corpus. It is an extension within PostgreSQL, not a reason to introduce a separate vector service for a small MVP. Do not embed Google Places data without confirming terms permit the intended processing and storage.

## 5. API outline

- `POST /api/v1/plans`: create or continue a plan. Request includes `conversation_id?`, preferences, and optional user message. Response includes conversation ID, validated plan, and caveats.
- `GET /api/v1/conversations/{id}`: retrieve allowed recent conversation/plan history for the client.
- `DELETE /api/v1/conversations/{id}`: clear user-associated history.
- `POST /api/v1/feedback`: submit useful/not-useful feedback.

The backend should own place search inside plan creation so client-submitted candidate data cannot be trusted as provider facts. Use Pydantic request/response models and OpenAPI-generated client types where practical.

## 6. Implementation phases

| Phase | Work | Exit criteria |
|---|---|---|
| 0. Discovery | Choose locality, user cohort, categories, currency, billing cap; review Google terms and attribution. | Scope and API limits documented. |
| 1. Foundation | Create `backend/` FastAPI app, `frontend/` React app, PostgreSQL config, migrations, environment examples, and local setup. | Both apps start locally; DB migration runs. |
| 2. UX and contracts | Sketch form, results, plan and failure states; define Pydantic and TypeScript contracts. | UX and API schema agreed. |
| 3. Places integration | Search, field masks, normalization, attribution, provider error handling. | Bounded candidates with provenance; no client-side secret. |
| 4. Planner and memory | Structured LLM output, grounding validation, Postgres conversation history and summary, context limits, clear-history support. | Multi-turn revision works and output references candidates only. |
| 5. React MVP | Responsive preferences, results/plan, revision, consent, accessible states. | Main journey works on mobile and desktop. |
| 6. Pilot | Evaluate grounding, fit, latency, privacy, accessibility, and spend with classmates. | No critical defects; feedback prioritized. |
| 7. Release | Production secrets, quotas, monitoring, privacy notice, retention, rollback. | Launch checklist and spend alerts active. |

## 7. Evaluation and operations

- Grounding: every stop maps to a candidate ID; target 100% in evaluation.
- Constraint fit: target at least 4/5 average on a human-rated prompt set before expanding the pilot.
- Conversation continuity: when asked to revise a prior plan, the assistant uses relevant prior constraints and does not silently replace explicit current preferences.
- Performance: target p95 under 10 seconds in normal provider conditions.
- Reliability: graceful fallback when Places or the LLM fails.
- Cost: configure daily/per-user budgets and alerts at 70% and 90%.
- Usability: test task completion with at least five student users.

## 8. Risks and mitigations

- **Stale or incomplete data:** surface provider details and caveats; ask users to verify hours and availability.
- **Hallucinated places:** restrict recommendations to candidate IDs and validate; provide deterministic fallback.
- **Unexpected billing:** request only needed fields, bound results, restrict keys, set quotas and alerts.
- **Terms or attribution issues:** use official APIs and follow current region-specific policies.
- **Location and history privacy:** offer manual location, request device location after user action, minimize retention, disclose processing, and support clearing conversation history.
- **Sparse locality coverage:** allow wider radius or changed filters and explain low coverage.
- **Unbounded LLM context:** cap recent turns, summarize older conversation, and avoid sending irrelevant history.

## 9. First backlog

1. Create the `backend/` FastAPI and `frontend/` React + TypeScript skeletons.
2. Add PostgreSQL, SQLAlchemy models, Alembic migrations, and local environment setup.
3. Configure Google Places API (New), restricted key, quotas, and budget alerts.
4. Implement `POST /api/v1/plans` with server-side search, LLM structured output, candidate-ID validation, and fallback.
5. Add conversation/message/plan persistence and a bounded context builder in PostgreSQL.
6. Build the React preference form and result/plan views, including revise and clear-history actions.
7. Add error/loading states, privacy notice, feedback, and pilot evaluation.

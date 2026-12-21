# DAYMARK

DAYMARK helps people turn a free afternoon into a practical local outing. It is a student MVP for people who know they want to go out but are unsure what nearby places fit their interests, time, budget, and travel preferences.

## The problem

Finding things to do nearby often means switching between maps, reviews, opening hours, and personal notes. A search result list still leaves the user to decide which places make sense together, how long to spend at each stop, and whether the outing fits the time and budget available.

## What DAYMARK does

Users enter a starting area or share their device location, describe what they feel like doing, and set practical preferences such as available time, budget, group size, indoor or outdoor setting, pace, travel mode, and accessibility needs. DAYMARK turns those details into an ordered itinerary grounded in places returned by Google Maps.

Each plan can include:

- A short explanation of why the outing fits the request.
- Specific suggested activities and time at each stop.
- Estimated travel time between stops when Google Routes API is available.
- A per-stop and total spend range when a budget is provided.
- Addresses and links to open each place in Google Maps.

The interface is a responsive React and TypeScript web app. The API is built with FastAPI and stores lightweight conversation context in PostgreSQL. It does not require an account.

## How it works

1. The frontend validates the user's preferences and sends them to the FastAPI backend.
2. If the user chooses **Use my location**, the browser requests location permission. Coordinates are used for the active search and route request. They are not saved in conversation history. Google Geocoding API can convert them to a readable address.
3. The backend searches Google Places API (New) for candidate places near the supplied locality or coordinates.
4. OpenRouter generates a structured itinerary using the user preferences and only those candidate place IDs. The backend validates the response and rejects unknown or repeated places.
5. When Google Routes API is enabled, the backend requests travel-time estimates for the stops. The result is shown with assumptions and caveats so users can verify details before leaving.

Provider keys are held by the backend. `LLM_PROVIDER` and `LLM_MODEL` select the planner provider and model/router; the default model setting is `openrouter/free`, which can route to different free models over time.

## Limitations

- Google Places coverage, place details, and results can vary by locality and by the APIs enabled for the configured key.
- Current location requires browser permission and operating-system location services. Readable addresses additionally require Google Geocoding API.
- Travel times are estimates and may be unavailable. Enable Google Routes API for them; users should check the Maps links for current directions.
- Budget allocations are AI-generated planning estimates, not current menu prices, ticket prices, or confirmed venue costs.
- Opening hours, availability, events, and reservations are not guaranteed. The MVP does not book or pay for activities.
- OpenRouter free models can be rate limited, unavailable, or inconsistent in response quality. A valid place search can still fail if model generation fails.
- Google place data and generated itinerary details are used for the active request and are not persisted as a place directory. Lightweight user criteria and generic conversation turns are stored in PostgreSQL for context continuity.
- Google Maps Platform terms, attribution, and data handling requirements apply. DAYMARK does not scrape Google Maps.

## Installation and configuration

### Requirements

- Python 3.11 or later
- Node.js and npm
- PostgreSQL
- A Google Maps Platform key with Places API (New) enabled; enable Routes API for travel estimates and Geocoding API for readable device locations
- An OpenRouter API key for AI planning

### Install dependencies

From the repository root, create the isolated Python environment and install the backend package:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .\backend
```

Install frontend packages:

```powershell
cd frontend
npm install
cd ..
```

For local development, create a PostgreSQL database named `what_can_i_do`. For deployment, create a Neon project instead. Copy `.env.example` to `.env` in the repository root:

```powershell
psql -U postgres -c "CREATE DATABASE what_can_i_do;"
Copy-Item .env.example .env
```

Set your database and provider credentials in `.env`; never put provider secrets in frontend variables or commit the file. For Neon, use the pooled URL for `DATABASE_URL` and (for migrations) the direct URL for `DIRECT_DATABASE_URL`. Both Neon URLs should retain the TLS query parameters provided by Neon. Standard `postgresql://` URLs are adapted to psycopg 3 by the backend. See Neon's [connection pooling guidance](https://neon.com/docs/connect/connection-pooling) and [secure connection guidance](https://neon.com/docs/connect/connect-securely). The supported configuration fields are documented in [docs/environment.md](docs/environment.md).

Apply the database schema through Alembic from the repository root:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### Local development

Run FastAPI and Vite in separate terminals:

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Run that command from `backend/`. In another terminal:

```powershell
npm run dev
```

Run the frontend command from `frontend/`. Vite proxies `/api` requests to FastAPI at `http://127.0.0.1:8000`. The app is available at `http://localhost:5173`; API documentation is at `http://localhost:8000/docs`.

For an HTTPS browser session during local development, expose the Vite server with ngrok (`ngrok http 5173`). The Vite proxy keeps API calls on the same browser origin. Browser location permission is still required.

### Render deployment

Deploy the API as a Render **Web Service** with `backend/` as its Root Directory:

| Setting | Value |
| --- | --- |
| Build Command | `pip install -r requirements.txt` |
| Pre-deploy Command | `alembic upgrade head` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |

Add `DATABASE_URL` as Neon's pooled connection string and `DIRECT_DATABASE_URL` as its direct connection string. Also set `OPENROUTER_API_KEY` and the required Google Maps API key as Render environment variables; do not commit them. `CORS_ORIGINS` remains configured for local development. The Vercel rewrite proxies production requests server-side, so the browser does not need direct cross-origin access to Render. Render's pre-deploy command is available on paid web services, private services, and background workers. If using a free web service, run Alembic from a trusted local environment with `DIRECT_DATABASE_URL` set before deploying, and repeat that for schema changes.

Deploy the frontend on Vercel with `frontend/` as its Root Directory, `npm ci` as its install command, `npm run build` as its build command, and `dist` as its output directory. Add an unprefixed Vercel environment variable named `API_BASE_URL` with the Render backend origin (for example, `https://daymark-1-irxo.onrender.com`, without `/api/v1` or a trailing slash). `frontend/vercel.json` reads this value in a server-side rewrite and proxies same-origin `/api/v1/*` requests to Render, so it is not inserted into the browser bundle. The Vite development server proxies the same paths to local FastAPI. See [Vercel rewrite configuration](https://vercel.com/docs/project-configuration/vercel-json) and [Render's FastAPI deployment guide](https://render.com/docs/deploy-fastapi).

## Project structure

```text
backend/       FastAPI application, provider adapters, schemas, database models, migrations
frontend/      React + TypeScript application and responsive styles
docs/          Software requirements and implementation plan
logs/          Local rotating FastAPI log output
```

## Further documentation

- [Software requirements specification](docs/srs.md)
- [Implementation plan](docs/implementation-plan.md)
- [Environment variables](docs/environment.md)

## Development checks

```powershell
# Frontend TypeScript check and production bundle
cd frontend
npm run build

# Backend syntax compilation (from repository root)
cd ..
.\.venv\Scripts\python.exe -m compileall -q backend\app
```

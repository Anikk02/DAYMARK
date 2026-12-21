# Environment variables

Copy the repository root `.env.example` to `.env` for local backend development. Keep provider credentials on the backend and out of frontend variables.

- `DATABASE_URL`: PostgreSQL connection string; the local database is `what_can_i_do`. For Neon app traffic, use its pooled connection URL (hostname contains `-pooler`) with TLS enabled. Standard `postgresql://` URLs are normalized to the installed psycopg 3 driver.
- `DIRECT_DATABASE_URL`: optional direct PostgreSQL URL used only by Alembic migrations. Set this to Neon's non-pooled URL while `DATABASE_URL` uses the pooled URL. Leave blank for local PostgreSQL or when a direct migration URL is not needed.
- `CORS_ORIGINS`: comma-separated browser origins allowed to call the API. Use the exact deployed frontend origin without a path, for example `https://markyourmoments.vercel.app`.
- `GOOGLE_MAPS_API_KEY` or `GOOGLE_MAPS_API_KEYS`: Google Places API (New), Routes API, and Geocoding API credentials. Enable these APIs in the Google Cloud project for place search, travel time estimates, and readable current-location addresses.
- `OPENROUTER_API_KEY` or `OPENROUTER_API_KEYS`: OpenRouter credentials for itinerary generation.
- `LLM_PROVIDER`: currently `openrouter`.
- `LLM_MODEL`: OpenRouter model identifier or router, for example `openrouter/free`.
- `LLM_TIMEOUT_SECONDS`: request timeout for plan generation.
- `PROVIDER_API_KEYS`: optional JSON object for multiple providers and keys. Keys are pooled separately by provider.
- `CONVERSATION_RETENTION_DAYS`: retention period for saved preference/context messages.

The app uses browser geolocation only after the user presses **Use my location** and grants permission. Coordinates are used for the active Places and route requests; they are not saved in conversation history. Google Routes API travel times and OpenRouter spend amounts are estimates and can be unavailable or vary.

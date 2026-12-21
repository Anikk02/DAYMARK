import json
import logging
import time

import httpx
from fastapi import HTTPException

from app.core.config import settings
from app.providers.api_keys import ProviderApiKeyRegistry

logger = logging.getLogger("what_can_i_do.openrouter")


def _extract_plan(response_data: dict) -> dict:
    choices = response_data.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        raise ValueError("response has no choice")
    choice = choices[0]
    message = choice.get("message") or {}
    if not isinstance(message, dict):
        raise ValueError("response message is not an object")
    content = message.get("parsed")
    if content is None:
        content = message.get("content")
    if isinstance(content, dict):
        plan = content
    elif isinstance(content, str):
        plan = json.loads(content)
    elif isinstance(content, list):
        text_parts = [part.get("text", "") for part in content if isinstance(part, dict) and isinstance(part.get("text"), str)]
        if not text_parts:
            raise ValueError("response content has no text")
        plan = json.loads("".join(text_parts))
    else:
        raise ValueError("response content is empty or unsupported")
    if not isinstance(plan, dict):
        raise ValueError("decoded plan is not an object")
    return plan


def _plan_schema(include_cost: bool) -> dict:
    stop_properties = {
        "place_id": {"type": "string"},
        "activity": {"type": "string"},
        "visit_minutes": {"type": "integer"},
    }
    stop_required = ["place_id", "activity", "visit_minutes"]
    if include_cost:
        stop_properties["estimated_spend_min"] = {"type": "number"}
        stop_properties["estimated_spend_max"] = {"type": "number"}
        stop_required.extend(["estimated_spend_min", "estimated_spend_max"])
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "summary": {"type": "string"},
            "stops": {"type": "array", "items": {"type": "object", "properties": stop_properties, "required": stop_required, "additionalProperties": False}},
            "assumptions": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["title", "summary", "stops", "assumptions"],
        "additionalProperties": False,
    }


def generate_plan(*, preferences: dict, context: dict, places: list[dict], api_keys: ProviderApiKeyRegistry) -> dict:
    provider = settings.llm_provider.strip().lower()
    keys = api_keys.available_keys(provider)
    if not keys:
        logger.warning("llm_planning_unconfigured provider=%s", provider)
        raise HTTPException(status_code=503, detail=f"AI planning is not configured. Add an API key for provider '{provider}'.")
    if not places:
        raise HTTPException(status_code=422, detail="No nearby places were found for these preferences.")
    if provider != "openrouter":
        raise HTTPException(status_code=501, detail=f"Planner adapter for provider '{provider}' is not implemented.")

    model = settings.llm_model.strip()
    if not model:
        logger.error("llm_model_not_configured provider=%s", provider)
        raise HTTPException(status_code=503, detail="Set LLM_MODEL in the root .env to an OpenRouter model ID.")

    candidates = [{"place_id": p["place_id"], "name": p["name"], "address": p.get("address"), "types": p.get("types", [])} for p in places]
    budget = preferences.get("budget_amount")
    prompt = {
        "role": "You are a practical local outing planner. Return a useful, realistic plan, not a directory listing.",
        "user_request": preferences.get("message") or "Plan an outing from these preferences.",
        "current_preferences": preferences,
        "recent_conversation": context,
        "verified_place_candidates": candidates,
        "instructions": [
            "Use only candidate place_id values and order stops into a coherent outing.",
            "Choose at most five stops so the itinerary stays concise and fits the user's available time.",
            "For each stop, say exactly what the user can do there and why it fits their interests.",
            "Set visit_minutes to time spent at the venue, not travel time. Reserve about a quarter of available_minutes for travel and transitions.",
            "If a budget is provided, estimate a low and high spend allocation per stop in the requested currency for the whole group; make allocations add up to no more than the user's total budget.",
            "Cost values are rough planning estimates, not current venue prices. Do not claim a menu price or entry fee unless it is explicitly supplied (none are supplied here). Mention uncertainty in assumptions.",
            "Do not invent opening hours, travel durations, availability, transit details, or unsupported venue facts.",
            "Respect group size, pace, setting, accessibility needs, and travel mode. Current request overrides earlier context.",
            "Avoid repeating the same type of venue unless the user explicitly requests it.",
            "Keep the title and summary concise and each activity description to one sentence.",
        ],
        "budget_estimates_requested": budget is not None,
    }
    request_body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Create grounded outing plans from supplied candidates. Follow the supplied JSON schema exactly. Never invent places or present estimates as confirmed prices."},
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_schema", "json_schema": {"name": "outing_plan", "strict": True, "schema": _plan_schema(budget is not None)}},
        "provider": {"require_parameters": True, "ignore": ["liquid"]},
        "reasoning": {"effort": "low", "summary": "concise"},
        "temperature": 0.25,
        "max_tokens": 4096,
    }

    data = None
    final_status = None
    for key in keys:
        for attempt in range(2):
            try:
                response = httpx.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "What Can I Do Today"},
                    json=request_body,
                    timeout=settings.llm_timeout_seconds,
                )
                response.raise_for_status()
                data = response.json()
                break
            except httpx.TimeoutException as exc:
                logger.warning("openrouter_plan_timeout model=%s timeout_seconds=%s", model, settings.llm_timeout_seconds)
                raise HTTPException(status_code=504, detail="AI planning timed out. Please retry.") from exc
            except httpx.HTTPStatusError as exc:
                final_status = exc.response.status_code
                logger.warning("openrouter_provider_error status=%s model=%s", final_status, model)
                if final_status in {401, 403, 429}:
                    api_keys.mark_unavailable("openrouter", key, cooldown_seconds=120 if final_status == 429 else 300)
                    break
                if final_status in {502, 503, 504} and attempt == 0:
                    time.sleep(0.75)
                    continue
                if final_status in {502, 503, 504}:
                    raise HTTPException(status_code=503, detail="OpenRouter is temporarily unavailable. Please retry shortly.") from exc
                if final_status == 402:
                    raise HTTPException(status_code=402, detail="OpenRouter rejected the request because of account or key limits.") from exc
                raise HTTPException(status_code=502, detail="OpenRouter rejected the planning request. Check model access and configuration.") from exc
            except httpx.HTTPError as exc:
                logger.warning("openrouter_network_error error_type=%s", type(exc).__name__)
                raise HTTPException(status_code=502, detail="OpenRouter is temporarily unreachable.") from exc
        if data is not None:
            break

    if data is None:
        if final_status == 429:
            raise HTTPException(status_code=429, detail="All configured OpenRouter keys are rate limited. Please retry later.")
        raise HTTPException(status_code=502, detail="No configured OpenRouter key was accepted. Check the key and account access.")

    try:
        result = _extract_plan(data)
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        choices = data.get("choices") or []
        message = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
        finish_reason = choices[0].get("finish_reason", "unknown") if choices and isinstance(choices[0], dict) else "missing"
        logger.warning(
            "openrouter_response_invalid error_type=%s content_type=%s parsed_type=%s finish_reason=%s routed_model=%s completion_tokens=%s reasoning_tokens=%s",
            type(exc).__name__,
            type(message.get("content")).__name__ if isinstance(message, dict) else "missing",
            type(message.get("parsed")).__name__ if isinstance(message, dict) else "missing",
            finish_reason,
            data.get("model", "unknown"),
            (data.get("usage") or {}).get("completion_tokens", "unknown"),
            ((data.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens", "unknown"),
        )
        if finish_reason == "length":
            raise HTTPException(status_code=502, detail="The selected free model cut off its plan response. Please retry; the request now allows a longer response.") from exc
        raise HTTPException(status_code=502, detail="OpenRouter returned an invalid response. Please retry.") from exc

    allowed = {place["place_id"] for place in places}
    validated = []
    used_ids = set()
    budget = preferences.get("budget_amount")
    for stop in result.get("stops", []):
        place_id = stop.get("place_id")
        if place_id not in allowed or place_id in used_ids:
            raise HTTPException(status_code=502, detail="AI returned an invalid or repeated place. Please retry.")
        used_ids.add(place_id)
        try:
            visit = int(stop.get("visit_minutes", 0))
            normalized = {"place_id": place_id, "activity": str(stop.get("activity", ""))[:500], "visit_minutes": visit}
            if budget is not None:
                minimum = float(stop.get("estimated_spend_min", 0))
                maximum = float(stop.get("estimated_spend_max", 0))
                if minimum < 0 or maximum < minimum:
                    raise ValueError("invalid spend range")
                normalized.update(estimated_spend_min=minimum, estimated_spend_max=maximum)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=502, detail="AI returned invalid visit time or spend estimates.") from exc
        if visit < 5 or visit > 720:
            raise HTTPException(status_code=502, detail="AI returned an invalid visit duration.")
        validated.append(normalized)

    if not validated or sum(stop["visit_minutes"] for stop in validated) > int(preferences.get("available_minutes", 1440)):
        raise HTTPException(status_code=502, detail="AI returned a plan outside your time limit. Please retry.")
    if budget is not None and sum(stop["estimated_spend_max"] for stop in validated) > float(budget):
        raise HTTPException(status_code=502, detail="AI returned estimates above your budget. Please retry.")
    if not isinstance(result.get("title"), str) or not isinstance(result.get("summary"), str):
        raise HTTPException(status_code=502, detail="AI returned an incomplete plan. Please retry.")
    result["stops"] = validated
    logger.info("openrouter_plan_validated stop_count=%s model=%s", len(validated), model)
    return result



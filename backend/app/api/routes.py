import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from uuid import UUID

from app.db.session import get_db
from app.models.conversation import Conversation, Message
from app.providers.api_keys import ProviderApiKeyRegistry
from app.providers.dependencies import get_provider_api_keys
from app.providers.geocoding import reverse_geocode
from app.providers.openrouter import generate_plan
from app.providers.places import search_places
from app.providers.routes import route_plan_legs
from app.schemas.plans import PlanRequest, PlanResponse
from app.schemas.places import PlaceSearchRequest, PlaceSearchResponse, ConversationHistory
from app.services.context import build_conversation_context

router = APIRouter()
logger = logging.getLogger("what_can_i_do.routes")


@router.get("/location/reverse-geocode")
def resolve_location_address(latitude: float, longitude: float,
                             api_keys: ProviderApiKeyRegistry = Depends(get_provider_api_keys)):
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise HTTPException(status_code=422, detail="Latitude or longitude is outside the valid range.")
    address = reverse_geocode(latitude=latitude, longitude=longitude, api_keys=api_keys)
    return {"formatted_address": address}


def get_or_create_conversation(conversation_id: UUID | None, db: Session) -> Conversation:
    if conversation_id:
        conversation = db.get(Conversation, conversation_id)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return conversation
    conversation = Conversation()
    db.add(conversation)
    db.flush()
    return conversation


def candidate_locations(payload) -> dict:
    return {"location": payload.location, "latitude": payload.latitude, "longitude": payload.longitude}


@router.post("/places/search", response_model=PlaceSearchResponse)
def places_search(payload: PlaceSearchRequest, db: Session = Depends(get_db), api_keys: ProviderApiKeyRegistry = Depends(get_provider_api_keys)):
    conversation = get_or_create_conversation(payload.conversation_id, db)
    criteria = {"location": payload.location, "interests": payload.interests,
                "setting": payload.setting, "radius_m": payload.radius_m}
    db.add(Message(conversation_id=conversation.id, role="user", content={"type": "place_search", "criteria": criteria}))
    db.commit()
    places = search_places(location=payload.location, interests=payload.interests, setting=payload.setting,
                           radius_m=payload.radius_m, latitude=payload.latitude, longitude=payload.longitude, api_keys=api_keys)
    logger.info("place_search_saved result_count=%s", len(places))
    caveats = ["Check current opening hours and availability with the venue."] if places else ["No places matched. Try broader interests or a different locality."]
    return {"conversation_id": conversation.id, "places": places, "caveats": caveats}


@router.get("/conversations/{conversation_id}", response_model=ConversationHistory)
def get_conversation(conversation_id: UUID, db: Session = Depends(get_db)):
    if db.get(Conversation, conversation_id) is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    rows = db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.desc()).limit(20)).all()
    turns = []
    for row in reversed(rows):
        content = row.content or {}
        criteria = content.get("criteria") if content.get("type") in {"place_search", "plan_request"} else None
        text = content.get("text") or content.get("message")
        if criteria:
            text = f"Plan: {criteria.get('location', '')}; interests: {', '.join(criteria.get('interests', [])) or 'any'}"
        if text:
            turns.append({"role": row.role, "text": text, "created_at": row.created_at, "criteria": criteria})
    logger.info("conversation_history_loaded turn_count=%s", len(turns))
    return {"conversation_id": conversation_id, "turns": turns}


@router.post("/plans", response_model=PlanResponse)
def create_plan(payload: PlanRequest, db: Session = Depends(get_db), api_keys: ProviderApiKeyRegistry = Depends(get_provider_api_keys)):
    conversation = get_or_create_conversation(payload.conversation_id, db)
    context = build_conversation_context(db, conversation.id)
    request_details = payload.model_dump(mode="json", exclude={"conversation_id"})
    criteria = {key: value for key, value in request_details.items() if key not in {"latitude", "longitude"}}
    places = search_places(location=payload.location, interests=payload.interests, setting=payload.setting,
                           radius_m=payload.radius_m, latitude=payload.latitude, longitude=payload.longitude, api_keys=api_keys)
    result = generate_plan(preferences=criteria, context=context, places=places, api_keys=api_keys)
    places_by_id = {place["place_id"]: place for place in places}
    leg_minutes = route_plan_legs(
        stops=result["stops"], places_by_id=places_by_id, location=payload.location,
        latitude=payload.latitude, longitude=payload.longitude, travel_mode=payload.travel_mode, api_keys=api_keys,
    )
    stops = []
    for stop, travel_minutes in zip(result["stops"], leg_minutes):
        place = places_by_id[stop["place_id"]]
        stops.append({**stop, "name": place["name"], "address": place.get("address"), "maps_uri": place.get("maps_uri"), "travel_minutes_from_previous": travel_minutes})

    visit_total = sum(stop["visit_minutes"] for stop in stops)
    travel_total = sum(value for value in leg_minutes if value is not None) if all(value is not None for value in leg_minutes) else None
    durations_adjusted = False
    if travel_total is not None and visit_total + travel_total > payload.available_minutes:
        excess = visit_total + travel_total - payload.available_minutes
        for stop in reversed(stops):
            reduction = min(excess, max(0, stop["visit_minutes"] - 5))
            stop["visit_minutes"] -= reduction
            excess -= reduction
            if excess <= 0:
                break
        if excess > 0:
            raise HTTPException(status_code=422, detail="The route and minimum visit times do not fit your available time. Try fewer interests or a larger time window.")
        durations_adjusted = True
        visit_total = sum(stop["visit_minutes"] for stop in stops)

    cost_min = sum(stop.get("estimated_spend_min", 0) for stop in stops) if payload.budget_amount is not None else None
    cost_max = sum(stop.get("estimated_spend_max", 0) for stop in stops) if payload.budget_amount is not None else None
    caveats = ["Spend amounts are rough planning estimates, not venue prices."] if payload.budget_amount is not None else ["Add a budget to receive per-stop spend estimates."]
    if travel_total is None:
        caveats.append("Route time is unavailable; check the Google Maps links for current travel estimates.")
    if durations_adjusted:
        caveats.append("Visit durations were shortened to fit the estimated travel time into your time window.")
    caveats.append("Verify current opening hours and availability with each venue.")
    response = {
        "conversation_id": conversation.id, "title": result["title"], "summary": result["summary"], "stops": stops,
        "total_visit_minutes": visit_total, "total_travel_minutes": travel_total,
        "estimated_total_min": cost_min, "estimated_total_max": cost_max, "currency": payload.currency,
        "assumptions": result.get("assumptions", []), "data_caveats": caveats, "status": "generated",
    }

    db.add(Message(conversation_id=conversation.id, role="user", content={"type": "plan_request", "criteria": criteria, "message": payload.message}))
    db.add(Message(conversation_id=conversation.id, role="assistant", content={"type": "plan_generated", "text": "Generated an outing plan from the current search."}))
    db.commit()
    logger.info("plan_generated stop_count=%s", len(stops))
    return response


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, db: Session = Depends(get_db)):
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conversation)
    db.commit()
    logger.info("conversation_deleted")



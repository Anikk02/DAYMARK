from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


class PlaceSearchRequest(BaseModel):
    conversation_id: UUID | None = None
    location: str = Field(default="Current location", min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    interests: list[str] = Field(default_factory=list, max_length=20)
    setting: str = Field(default="any", pattern="^(any|indoor|outdoor)$")
    radius_m: int = Field(default=5000, ge=250, le=50000)


class PlaceResult(BaseModel):
    place_id: str
    name: str
    address: str | None = None
    types: list[str] = Field(default_factory=list)
    maps_uri: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    attributions: list[dict] = Field(default_factory=list)


class PlaceSearchResponse(BaseModel):
    conversation_id: UUID
    places: list[PlaceResult]
    provider: str = "Google Maps"
    caveats: list[str] = Field(default_factory=list)


class ConversationTurn(BaseModel):
    role: str
    text: str
    created_at: datetime
    criteria: dict | None = None


class ConversationHistory(BaseModel):
    conversation_id: UUID
    turns: list[ConversationTurn]

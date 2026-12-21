from pydantic import BaseModel, Field, model_validator
from uuid import UUID


class PlanRequest(BaseModel):
    conversation_id: UUID | None = None
    message: str | None = Field(default=None, max_length=4000)
    location: str = Field(default="Current location", min_length=2, max_length=200)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    radius_m: int = Field(default=5000, ge=250, le=50000)
    available_minutes: int = Field(ge=30, le=1440)
    budget_amount: float | None = Field(default=None, ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    interests: list[str] = Field(default_factory=list, max_length=20)
    group_size: int = Field(default=1, ge=1, le=50)
    setting: str = Field(default="any", pattern="^(any|indoor|outdoor)$")
    travel_mode: str = Field(default="WALK", pattern="^(WALK|DRIVE|TRANSIT|BICYCLE)$")
    pace: str = Field(default="balanced", pattern="^(relaxed|balanced|active)$")
    accessibility_needs: list[str] = Field(default_factory=list, max_length=20)
    locale: str = Field(default="en", max_length=20)

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be provided together")
        if self.location == "Current location" and self.latitude is None:
            raise ValueError("provide a locality or current device coordinates")
        return self


class PlanStop(BaseModel):
    place_id: str
    name: str
    address: str | None = None
    activity: str
    visit_minutes: int = Field(ge=5, le=720)
    travel_minutes_from_previous: int | None = Field(default=None, ge=0, le=720)
    estimated_spend_min: float | None = Field(default=None, ge=0)
    estimated_spend_max: float | None = Field(default=None, ge=0)
    maps_uri: str | None = None


class PlanResponse(BaseModel):
    conversation_id: UUID
    title: str
    summary: str
    stops: list[PlanStop]
    total_visit_minutes: int
    total_travel_minutes: int | None = None
    estimated_total_min: float | None = None
    estimated_total_max: float | None = None
    currency: str = "INR"
    assumptions: list[str] = Field(default_factory=list)
    data_caveats: list[str] = Field(default_factory=list)
    status: str = "generated"

from typing import Any
from pydantic import BaseModel, Field, HttpUrl


class SearchRequest(BaseModel):
    category_id: int = Field(default=1, ge=1)
    marka_id: int | None = Field(default=None, ge=1)
    model_id: int | None = Field(default=None, ge=1)
    region_id: int | None = Field(default=None, ge=1)
    city_id: int | None = Field(default=None, ge=1)
    year_from: int | None = Field(default=None, ge=1900)
    year_to: int | None = Field(default=None, ge=1900)
    price_from: int | None = Field(default=None, ge=0)
    price_to: int | None = Field(default=None, ge=0)
    page: int = Field(default=0, ge=0)
    size: int = Field(default=20, ge=1, le=100)
    custom_not: int = Field(default=1, description="1 = exclude not-cleared customs cars")
    abroad_not: int = Field(default=0, description="0 = show both local and imported cars")


class CarCard(BaseModel):
    title: str | None = None
    year: int | None = None
    url: str | None = None
    photo: str | None = None
    price_usd: int | None = None
    price_uah: int | None = None
    mileage_km: int | None = None
    location: str | None = None
    fuel: str | None = None
    engine_volume_l: float | None = None
    gearbox: str | None = None
    plate: str | None = None
    vin: str | None = None
    posted_date: str | None = None
    description: str | None = None
    raw_text: str | None = None


class SearchResponse(BaseModel):
    query_url: str
    total_estimate: int | None = None
    page: int
    size: int
    cars: list[CarCard]


class CarDetails(BaseModel):
    url: str
    title: str | None = None
    price_usd: int | None = None
    price_uah: int | None = None
    location: str | None = None
    vin: str | None = None
    plate: str | None = None
    description: str | None = None
    seller_name: str | None = None
    photos: list[str] = []
    raw_text: str | None = None
    raw: dict[str, Any] | None = None

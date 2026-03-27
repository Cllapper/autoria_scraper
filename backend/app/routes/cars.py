from fastapi import APIRouter, Query

from app.schemas import CarDetails, SearchRequest, SearchResponse
from app.services.auto_ria_scraper import AutoRiaScraper

router = APIRouter(prefix="/api", tags=["cars"])


@router.post("/search", response_model=SearchResponse)
async def search_cars(payload: SearchRequest):
    scraper = AutoRiaScraper()
    query_url, total_estimate, cars = await scraper.search(payload)
    return SearchResponse(
        query_url=query_url,
        total_estimate=total_estimate,
        page=payload.page,
        size=payload.size,
        cars=cars,
    )


@router.get("/car", response_model=CarDetails)
async def car_details(url: str = Query(..., description="Полный URL объявления AUTO.RIA")):
    scraper = AutoRiaScraper()
    return await scraper.get_car_details(url)

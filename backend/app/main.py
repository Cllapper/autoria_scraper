from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes.cars import router as cars_router

app = FastAPI(title="AUTO.RIA Fragile Scraper API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(cars_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    auto_ria_base_url: str = os.getenv("AUTO_RIA_BASE_URL", "https://auto.ria.com").rstrip("/")
    auto_ria_locale: str = os.getenv("AUTO_RIA_LOCALE", "uk")
    request_timeout: float = float(os.getenv("REQUEST_TIMEOUT", "20"))
    allowed_origins: list[str] = None

    def __post_init__(self):
        origins = os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:5000,http://localhost:5000")
        object.__setattr__(self, "allowed_origins", [x.strip() for x in origins.split(",") if x.strip()])


settings = Settings()

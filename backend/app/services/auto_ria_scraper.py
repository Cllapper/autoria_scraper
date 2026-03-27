from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlencode, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, Tag
from fastapi import HTTPException

from app.config import settings
from app.schemas import CarCard, CarDetails, SearchRequest


UA_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/136.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "uk-UA,uk;q=0.9,ru;q=0.8,en-US;q=0.7,en;q=0.6",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}

FUEL_WORDS = (
    "Бензин",
    "Дизель",
    "Газ",
    "Газ/Бензин",
    "Електро",
    "Гібрид",
    "Гібрид (HEV)",
    "Плагін-гібрид",
    "Гібрид (PHEV)",
)

GEARBOX_WORDS = (
    "Автомат",
    "Ручна / Механіка",
    "Роботизована",
    "Варіатор",
    "Типтронік",
    "Не вказано",
)

VIN_RE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
DATE_RE = re.compile(r"\b\d{2}\.\d{2}\.\d{4}\b")
USD_RE = re.compile(r"(?:^|[^\d])(\d{1,3}(?:[ \u00A0]\d{3})*|\d+)\s*\$")
UAH_RE = re.compile(r"(?:•|^|[^\d])(\d{1,3}(?:[ \u00A0]\d{3})*|\d+)\s*(?:грн|гривень)")
YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
ENGINE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*л\.")
MILEAGE_RE = re.compile(r"(\d[\d\s]*)\s*тис\.\s*км")
PLATE_RE = re.compile(
    r"\b(?:[A-ZА-ЯІЇЄ]{2}\s?\d{4}\s?[A-ZА-ЯІЇЄ]{2}|"
    r"[A-ZА-ЯІЇЄ]{2}\d{4}[A-ZА-ЯІЇЄ]{2}|"
    r"\d{4}\s?[A-ZА-ЯІЇЄ]{2}\s?\d{2})\b",
    re.IGNORECASE,
)


@dataclass
class FetchResult:
    url: str
    html: str


class AutoRiaScraper:
    def __init__(self) -> None:
        self.base_url = settings.auto_ria_base_url
        self.locale = settings.auto_ria_locale
        self.timeout = settings.request_timeout

    async def _fetch_html(self, url: str) -> FetchResult:
        async with httpx.AsyncClient(headers=UA_HEADERS, follow_redirects=True, timeout=self.timeout) as client:
            response = await client.get(url)
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"AUTO.RIA returned HTTP {response.status_code}")
        if not response.text.strip():
            raise HTTPException(status_code=502, detail="AUTO.RIA returned empty HTML")
        return FetchResult(url=str(response.url), html=response.text)

    def build_search_url(self, payload: SearchRequest) -> str:
        params: list[tuple[str, str | int]] = [
            ("indexName", "auto,order_auto,newauto_search"),
            ("categories.main.id", payload.category_id),
            ("page", payload.page),
            ("size", payload.size),
            ("custom.not", payload.custom_not),
            ("abroad.not", payload.abroad_not),
        ]
        if payload.marka_id:
            params.append(("brand.id[0]", payload.marka_id))
        if payload.model_id:
            params.append(("model.id[0]", payload.model_id))
        if payload.region_id:
            params.append(("region.id[0]", payload.region_id))
        if payload.city_id:
            params.append(("city.id[0]", payload.city_id))
        if payload.year_from:
            params.append(("year[0].gte", payload.year_from))
        if payload.year_to:
            params.append(("year[0].lte", payload.year_to))
        if payload.price_from:
            params.append(("price.USD.gte", payload.price_from))
        if payload.price_to:
            params.append(("price.USD.lte", payload.price_to))

        query = urlencode(params)
        return f"{self.base_url}/{self.locale}/search/?{query}"

    async def search(self, payload: SearchRequest):
        url = self.build_search_url(payload)
        fetched = await self._fetch_html(url)
        total_estimate, cars = self.parse_search_page(fetched.html, fetched.url)
        return fetched.url, total_estimate, cars

    async def get_car_details(self, url: str) -> CarDetails:
        parsed = urlparse(url)
        if parsed.netloc and "auto.ria.com" not in parsed.netloc:
            raise HTTPException(status_code=400, detail="Only auto.ria.com URLs are allowed")
        fetched = await self._fetch_html(url)
        return self.parse_car_page(fetched.html, fetched.url)

    def parse_search_page(self, html: str, base_url: str) -> tuple[int | None, list[CarCard]]:
        soup = BeautifulSoup(html, "html.parser")
        total_estimate = self._extract_total_estimate(soup)

        listing_links: list[Tag] = []
        seen_links: set[str] = set()
        for a in soup.find_all("a", href=True):
            href = str(a.get("href", "")).strip()
            if "/auto_" not in href or not href.endswith(".html"):
                continue
            absolute = urljoin(base_url, href)
            if absolute in seen_links:
                continue
            seen_links.add(absolute)
            listing_links.append(a)

        cards: list[CarCard] = []
        seen_urls: set[str] = set()
        for link in listing_links:
            absolute = urljoin(base_url, str(link.get("href")))
            if absolute in seen_urls:
                continue
            container = self._find_listing_container(link)
            if container is None:
                continue
            card = self._parse_listing_container(container, link, absolute)
            if not card.title and not card.price_usd and not card.location:
                continue
            seen_urls.add(absolute)
            cards.append(card)
        return total_estimate, cards

    def parse_car_page(self, html: str, base_url: str) -> CarDetails:
        soup = BeautifulSoup(html, "html.parser")
        title = self._first_text(
            soup.select_one("h1"),
            soup.select_one("meta[property='og:title']"),
            soup.title,
        )
        price_block_text = self._collect_text(soup)
        price_usd = self._extract_number(USD_RE, price_block_text)
        price_uah = self._extract_number(UAH_RE, price_block_text)
        location = self._extract_location_from_full_page(soup)
        vin = self._extract_match(VIN_RE, price_block_text)
        plate = self._extract_plate(price_block_text)
        description = self._extract_description_full_page(soup)
        seller_name = self._extract_seller_name(soup)
        photos = self._extract_photos(soup, base_url)

        return CarDetails(
            url=base_url,
            title=title,
            price_usd=price_usd,
            price_uah=price_uah,
            location=location,
            vin=vin,
            plate=plate,
            description=description,
            seller_name=seller_name,
            photos=photos,
            raw_text=self._normalize_space(price_block_text)[:12000],
            raw={
                "photos_count": len(photos),
            },
        )

    def _find_listing_container(self, link: Tag) -> Tag | None:
        current: Tag | None = link
        for _ in range(8):
            if current is None or not isinstance(current, Tag):
                break
            text = self._collect_text(current)
            normalized = self._normalize_space(text)
            if "/auto_" in str(current) and (USD_RE.search(text) or MILEAGE_RE.search(text) or "без пробігу" in text):
                if 80 <= len(normalized) <= 3000:
                    return current
            current = current.parent if isinstance(current.parent, Tag) else None
        return None

    def _parse_listing_container(self, container: Tag, link: Tag, absolute_url: str) -> CarCard:
        title = self._normalize_space(link.get_text(" ", strip=True)) or None
        container_text = self._collect_text(container)
        lines = self._lines(container_text)

        if not title:
            title = self._guess_title_from_lines(lines)

        year = None
        if title:
            m = YEAR_RE.search(title)
            if m:
                year = int(m.group(1))

        price_usd = self._extract_number(USD_RE, container_text)
        price_uah = self._extract_number(UAH_RE, container_text)
        mileage_km = self._extract_mileage(container_text)
        location = self._extract_location(lines)
        fuel = self._extract_fuel(container_text)
        engine_volume_l = self._extract_engine(container_text)
        gearbox = self._extract_gearbox(container_text)
        vin = self._extract_match(VIN_RE, container_text)
        plate = self._extract_plate(container_text)
        posted_date = self._extract_match(DATE_RE, container_text)
        description = self._extract_description(lines)
        photo = self._extract_first_image(container, absolute_url)

        return CarCard(
            title=title,
            year=year,
            url=absolute_url,
            photo=photo,
            price_usd=price_usd,
            price_uah=price_uah,
            mileage_km=mileage_km,
            location=location,
            fuel=fuel,
            engine_volume_l=engine_volume_l,
            gearbox=gearbox,
            plate=plate,
            vin=vin,
            posted_date=posted_date,
            description=description,
            raw_text=self._normalize_space(container_text)[:4000],
        )

    def _extract_total_estimate(self, soup: BeautifulSoup) -> int | None:
        text = self._collect_text(soup)
        patterns = [
            re.compile(r"#\s*(\d[\d\s+]*)\s+оголош"),
            re.compile(r"(\d[\d\s+]*)\s+оголошень про продаж"),
        ]
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                value = re.sub(r"\D", "", match.group(1))
                if value:
                    return int(value)
        return None

    def _extract_first_image(self, container: Tag, base_url: str) -> str | None:
        for img in container.find_all("img"):
            for attr in ("src", "data-src", "data-srcset", "srcset"):
                value = img.get(attr)
                if not value:
                    continue
                candidate = str(value).split(",")[0].strip().split(" ")[0]
                if candidate.startswith("data:image"):
                    continue
                return urljoin(base_url, candidate)
        return None

    def _extract_photos(self, soup: BeautifulSoup, base_url: str) -> list[str]:
        photos: list[str] = []
        seen: set[str] = set()
        for img in soup.find_all("img"):
            for attr in ("src", "data-src", "data-srcset", "srcset"):
                value = img.get(attr)
                if not value:
                    continue
                candidate = str(value).split(",")[0].strip().split(" ")[0]
                if not candidate or candidate.startswith("data:image"):
                    continue
                absolute = urljoin(base_url, candidate)
                if absolute in seen:
                    continue
                seen.add(absolute)
                photos.append(absolute)
                break
        return photos[:50]

    def _extract_mileage(self, text: str) -> int | None:
        if "без пробігу" in text:
            return 0
        match = MILEAGE_RE.search(text)
        if not match:
            return None
        value = int(re.sub(r"\D", "", match.group(1)))
        return value * 1000

    def _extract_location(self, lines: list[str]) -> str | None:
        for i, line in enumerate(lines):
            if "км" in line or "без пробігу" in line:
                for candidate in lines[i + 1:i + 4]:
                    if self._looks_like_location(candidate):
                        return candidate.replace("( від )", "").strip()
        for line in lines:
            if self._looks_like_location(line):
                return line.replace("( від )", "").strip()
        return None

    def _extract_location_from_full_page(self, soup: BeautifulSoup) -> str | None:
        lines = self._lines(self._collect_text(soup))
        for i, line in enumerate(lines):
            if line in {"Легкові з пробігом", "Легковые с пробегом"}:
                for candidate in lines[i + 1:i + 8]:
                    if self._looks_like_location(candidate):
                        return candidate
        for line in lines:
            if self._looks_like_location(line):
                return line
        return None

    def _extract_fuel(self, text: str) -> str | None:
        for fuel in sorted(FUEL_WORDS, key=len, reverse=True):
            if fuel in text:
                return fuel
        return None

    def _extract_engine(self, text: str) -> float | None:
        match = ENGINE_RE.search(text)
        if not match:
            return None
        return float(match.group(1).replace(",", "."))

    def _extract_gearbox(self, text: str) -> str | None:
        for gearbox in sorted(GEARBOX_WORDS, key=len, reverse=True):
            if gearbox in text:
                return gearbox
        return None

    def _extract_description(self, lines: list[str]) -> str | None:
        skip_markers = (
            "Перевірений VIN",
            "AUTO.RIA перевірив",
            "Перевірити всю історію",
            "Відеоповідомлення",
            "новий",
            "Вперше на AUTO.RIA",
        )
        picked: list[str] = []
        for line in lines:
            if not line or len(line) < 20:
                continue
            if line.startswith("http") or "/auto_" in line:
                continue
            if USD_RE.search(line) or DATE_RE.search(line):
                continue
            if any(marker in line for marker in skip_markers):
                continue
            if "оголош" in line.lower():
                continue
            if YEAR_RE.search(line) and len(line) <= 40:
                continue
            if any(word in line for word in FUEL_WORDS + GEARBOX_WORDS):
                continue
            if "км" in line:
                continue
            if self._looks_like_location(line):
                continue
            picked.append(line)
        if not picked:
            return None
        return self._normalize_space(" ".join(picked[:3]))[:1200]

    def _extract_description_full_page(self, soup: BeautifulSoup) -> str | None:
        selectors = [
            ".description-container",
            ".description",
            "section[class*='description']",
            "div[class*='description']",
            "p",
        ]
        texts: list[str] = []
        for selector in selectors:
            for node in soup.select(selector):
                text = self._normalize_space(node.get_text(" ", strip=True))
                if len(text) >= 60:
                    texts.append(text)
            if texts:
                break
        if not texts:
            return None
        return texts[0][:3000]

    def _extract_seller_name(self, soup: BeautifulSoup) -> str | None:
        selectors = [
            ".seller_info_name",
            ".seller_info .name",
            "[class*='seller'] [class*='name']",
            "[data-qa='seller-name']",
        ]
        for selector in selectors:
            node = soup.select_one(selector)
            if not node:
                continue
            text = self._normalize_space(node.get_text(" ", strip=True))
            if text:
                return text
        return None

    def _extract_match(self, pattern: re.Pattern[str], text: str) -> str | None:
        match = pattern.search(text)
        return match.group(0) if match else None

    def _extract_plate(self, text: str) -> str | None:
        for match in PLATE_RE.finditer(text):
            value = self._normalize_space(match.group(0)).upper()
            if value and len(value) >= 6:
                return value
        return None

    def _extract_number(self, pattern: re.Pattern[str], text: str) -> int | None:
        match = pattern.search(text)
        if not match:
            return None
        digits = re.sub(r"\D", "", match.group(1))
        return int(digits) if digits else None

    def _guess_title_from_lines(self, lines: list[str]) -> str | None:
        for line in lines:
            if YEAR_RE.search(line) and len(line) >= 8:
                return line
        return None

    def _looks_like_location(self, value: str) -> bool:
        if not value or len(value) > 80:
            return False
        lowered = value.lower()
        if any(token in lowered for token in ("бензин", "дизель", "гібрид", "автомат", "км", "грн", "$")):
            return False
        if DATE_RE.search(value) or VIN_RE.search(value):
            return False
        location_hints = ("київ", "одеса", "львів", "дніпро", "харків", "луцьк", "смiла", "сміла", "( від )", "від")
        if any(hint in lowered for hint in location_hints):
            return True
        return bool(re.search(r"^[A-ZА-ЯІЇЄ][^\d$]{1,60}$", value))

    def _first_text(self, *nodes: Tag | None) -> str | None:
        for node in nodes:
            if node is None:
                continue
            if node.name == "meta":
                value = node.get("content")
                if value:
                    return self._normalize_space(str(value))
            text = self._normalize_space(node.get_text(" ", strip=True))
            if text:
                return text
        return None

    def _collect_text(self, node: Tag) -> str:
        return node.get_text("\n", strip=True)

    def _lines(self, text: str) -> list[str]:
        raw_lines = [self._normalize_space(part) for part in text.split("\n")]
        return [line for line in raw_lines if line]

    def _normalize_space(self, value: str) -> str:
        return re.sub(r"\s+", " ", value or "").strip()

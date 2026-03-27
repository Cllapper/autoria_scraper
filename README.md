# AUTO.RIA fragile scraper stack

Two separate parts:

- `backend/` — a FastAPI API that **scrapes HTML** pages from AUTO.RIA
- `frontend/` — a separate Flask frontend that sends requests to the backend API

## Important

This is **not** the official AUTO.RIA Developers API.

The project is intentionally built as a **fragile HTML scraper**:
- it loads a regular AUTO.RIA search HTML page
- it extracts listing cards from HTML/text
- it works until the current site markup changes

So this is exactly the variant you asked for.

## What the backend does

- `GET /api/health`
- `POST /api/search` — scrapes AUTO.RIA search results
- `GET /api/car?url=...` — scrapes a specific listing page

## Supported search filters

The backend builds URLs like `https://auto.ria.com/uk/search/` and adds query params used on regular AUTO.RIA search pages:

- `categories.main.id`
- `brand.id[0]`
- `model.id[0]`
- `region.id[0]`
- `city.id[0]`
- `year[0].gte`
- `year[0].lte`
- `price.USD.gte`
- `price.USD.lte`
- `page`
- `size`

## Run backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Check:

- `GET http://127.0.0.1:8000/api/health`

## Run frontend

```bash
cd frontend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open:

- `http://127.0.0.1:5000`

## Example request to backend

```http
POST /api/search
Content-Type: application/json
```

```json
{
  "category_id": 1,
  "marka_id": 84,
  "model_id": 62188,
  "region_id": 10,
  "city_id": 10,
  "year_from": 2020,
  "year_to": 2024,
  "price_from": 20000,
  "price_to": 35000,
  "page": 0,
  "size": 20
}
```

## Limitations

- This is a scraper, not a stable API client.
- If AUTO.RIA changes HTML or anti-bot protection, the parser will need updates.
- Seller phone numbers are not collected.
- Brand/model dictionaries are not fetched by the backend, so frontend fields are entered manually by ID.

## Possible improvements

- add Selenium/Playwright fallback
- add cache
- add automatic `marka_id` / `model_id` detection by name
- add a database and price change history
- wrap everything in Docker Compose

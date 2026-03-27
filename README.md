# AUTO.RIA fragile scraper stack

Две отдельные части:

- `backend/` — API на FastAPI, которое **скрейпит HTML** страниц AUTO.RIA
- `frontend/` — отдельный Flask-фронт, который отправляет запросы в backend API

## Что важно

Это **не** официальный Developers API AUTO.RIA.

Проект специально построен как **хрупкий HTML-скрейпер**:
- берёт обычную HTML-страницу поиска AUTO.RIA
- собирает карточки объявлений по HTML/тексту
- работает, пока текущая разметка сайта не изменится

То есть это именно тот вариант, который ты просил.

## Что умеет backend

- `GET /api/health`
- `POST /api/search` — скрейпит поисковую выдачу AUTO.RIA
- `GET /api/car?url=...` — скрейпит страницу конкретного объявления

## Поддерживаемые фильтры поиска

Backend собирает URL вида `https://auto.ria.com/uk/search/` и добавляет query-параметры, которые используются на обычных поисковых страницах AUTO.RIA:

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

## Запуск backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Проверка:

- `GET http://127.0.0.1:8000/api/health`

## Запуск frontend

```bash
cd frontend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Открыть:

- `http://127.0.0.1:5000`

## Пример запроса к backend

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

## Ограничения

- Это скрейпер, а не стабильный API-клиент.
- Если AUTO.RIA поменяет HTML или антибот-защиту, парсер надо будет править.
- Телефоны продавцов здесь не собираются.
- Справочники марок/моделей через backend не подтягиваются, поэтому во фронте поля вводятся вручную по ID.

## Что можно улучшить дальше

- добавить Selenium/Playwright fallback
- добавить кэш
- добавить автоопределение `marka_id` / `model_id` по названию
- добавить БД и историю изменений цен
- завернуть всё в Docker Compose

import os
from urllib.parse import quote_plus

import requests
from dotenv import load_dotenv
from flask import Flask, render_template, request

load_dotenv()

app = Flask(__name__)
BACKEND_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))


def to_int(value: str | None):
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    return int(value)


@app.route("/", methods=["GET", "POST"])
def index():
    results = None
    detail = None
    error = None
    form_data = {
        "category_id": "1",
        "marka_id": "",
        "model_id": "",
        "region_id": "",
        "city_id": "",
        "year_from": "",
        "year_to": "",
        "price_from": "",
        "price_to": "",
        "page": "0",
        "size": "20",
        "details_url": "",
    }

    if request.method == "POST":
        form_data.update(request.form.to_dict())
        action = request.form.get("action")

        try:
            if action == "search":
                payload = {
                    "category_id": to_int(form_data["category_id"]) or 1,
                    "marka_id": to_int(form_data["marka_id"]),
                    "model_id": to_int(form_data["model_id"]),
                    "region_id": to_int(form_data["region_id"]),
                    "city_id": to_int(form_data["city_id"]),
                    "year_from": to_int(form_data["year_from"]),
                    "year_to": to_int(form_data["year_to"]),
                    "price_from": to_int(form_data["price_from"]),
                    "price_to": to_int(form_data["price_to"]),
                    "page": to_int(form_data["page"]) or 0,
                    "size": to_int(form_data["size"]) or 20,
                }
                response = requests.post(f"{BACKEND_BASE_URL}/api/search", json=payload, timeout=60)
                response.raise_for_status()
                results = response.json()
            elif action == "details":
                details_url = form_data["details_url"].strip()
                encoded_url = quote_plus(details_url)
                response = requests.get(f"{BACKEND_BASE_URL}/api/car?url={encoded_url}", timeout=60)
                response.raise_for_status()
                detail = response.json()
        except Exception as exc:
            error = str(exc)

    return render_template(
        "index.html",
        backend_base_url=BACKEND_BASE_URL,
        results=results,
        detail=detail,
        error=error,
        form_data=form_data,
    )


if __name__ == "__main__":
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=True)

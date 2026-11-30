import pytest
from fastapi.testclient import TestClient

import main
from main import app

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def reset_db():
    main.seed()
    yield


NEW_BOOK = {"title": "Белый пароход", "author": "Чингиз Айтматов", "year": 1970, "genre": "novel", "price_usd": 9.9}


# ================= ПОЗИТИВНЫЕ ТЕСТЫ =================

def test_list_books():
    """LIST: GET /books возвращает 200 и список из 3 стартовых книг."""
    r = client.get("/books")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) == 3


def test_list_books_filter_by_genre():
    """LIST: фильтр ?genre=it возвращает только IT-книги."""
    r = client.get("/books", params={"genre": "it"})
    assert r.status_code == 200
    assert [b["title"] for b in r.json()] == ["Чистый код"]


def test_list_books_limit():
    """LIST: параметр ?limit=2 ограничивает количество книг."""
    r = client.get("/books", params={"limit": 2})
    assert r.status_code == 200
    assert len(r.json()) == 2


def test_detail_book():
    """DETAIL: GET /books/1 возвращает 200 и правильную книгу."""
    r = client.get("/books/1")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == 1
    assert data["title"] == "Мастер и Маргарита"
    assert set(data) == {"id", "title", "author", "year", "genre", "price_usd"}


def test_create_book():
    """POST /books создаёт книгу (201) и она появляется в DETAIL."""
    r = client.post("/books", json=NEW_BOOK)
    assert r.status_code == 201
    book_id = r.json()["id"]
    assert client.get(f"/books/{book_id}").json()["title"] == NEW_BOOK["title"]


def test_update_book():
    """PUT /books/1 обновляет данные книги (200)."""
    payload = {**NEW_BOOK, "title": "Новое название"}
    r = client.put("/books/1", json=payload)
    assert r.status_code == 200
    assert r.json()["title"] == "Новое название"


def test_delete_book():
    """DELETE /books/1 возвращает 204, после чего книга даёт 404."""
    assert client.delete("/books/1").status_code == 204
    assert client.get("/books/1").status_code == 404


def test_price_in_kgs():
    """GET /books/1/price-kgs считает цену в сомах через внешний сервис."""
    r = client.get("/books/1/price-kgs")
    assert r.status_code == 200
    assert r.json()["price_kgs"] == round(12.5 * 87.45, 2)


def test_openapi_docs_available():
    """Документация Swagger /docs и схема /openapi.json доступны (200)."""
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert "/books" in schema["paths"] and "/books/{book_id}" in schema["paths"]


# ================= НЕГАТИВНЫЕ ТЕСТЫ / ОШИБКИ =================

def test_detail_not_found_404():
    """404: запрос несуществующей книги /books/9999."""
    r = client.get("/books/9999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Книга не найдена"


def test_update_not_found_404():
    """404: обновление несуществующей книги."""
    assert client.put("/books/9999", json=NEW_BOOK).status_code == 404


def test_delete_not_found_404():
    """404: удаление несуществующей книги."""
    assert client.delete("/books/9999").status_code == 404


def test_create_empty_title_400():
    """400: книга с пустым названием не создаётся."""
    r = client.post("/books", json={**NEW_BOOK, "title": "   "})
    assert r.status_code == 400


def test_list_invalid_limit_400():
    """400: ?limit=0 для списка недопустим."""
    assert client.get("/books", params={"limit": 0}).status_code == 400


def test_create_duplicate_409():
    """409: повторное создание той же книги — конфликт."""
    client.post("/books", json=NEW_BOOK)
    assert client.post("/books", json=NEW_BOOK).status_code == 409


def test_create_missing_field_422():
    """422: нет обязательного поля author."""
    bad = {k: v for k, v in NEW_BOOK.items() if k != "author"}
    assert client.post("/books", json=bad).status_code == 422


def test_create_wrong_type_422():
    """422: year передан строкой, а не числом."""
    assert client.post("/books", json={**NEW_BOOK, "year": "давно"}).status_code == 422


def test_create_negative_price_422():
    """422: отрицательная цена не проходит валидацию."""
    assert client.post("/books", json={**NEW_BOOK, "price_usd": -5}).status_code == 422


def test_detail_invalid_id_422():
    """422: id книги не число (/books/abc)."""
    assert client.get("/books/abc").status_code == 422


def test_method_not_allowed_405():
    """405: метод PATCH для /books не поддерживается."""
    assert client.patch("/books").status_code == 405


def test_external_service_down_502(monkeypatch):
    """502 Bad Gateway: внешний сервис курсов валют упал."""
    def broken():
        raise main.ExternalServiceError()
    monkeypatch.setattr(main, "fetch_usd_to_kgs_rate", broken)
    r = client.get("/books/1/price-kgs")
    assert r.status_code == 502
    assert "Bad Gateway" in r.json()["detail"]


def test_external_service_timeout_504(monkeypatch):
    """504 Gateway Timeout: внешний сервис не ответил вовремя."""
    def slow():
        raise main.ExternalServiceTimeout()
    monkeypatch.setattr(main, "fetch_usd_to_kgs_rate", slow)
    assert client.get("/books/1/price-kgs").status_code == 504


def test_internal_server_error_500(monkeypatch):
    """500: непредвиденная ошибка на сервере обрабатывается и не роняет API."""
    def crash():
        raise RuntimeError("boom")
    monkeypatch.setattr(main, "fetch_usd_to_kgs_rate", crash)
    r = client.get("/books/1/price-kgs")
    assert r.status_code == 500
    assert r.json()["detail"] == "Внутренняя ошибка сервера"

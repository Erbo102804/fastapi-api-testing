from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(
    title="Library API",
    description="API библиотеки книг: список, детальная страница, CRUD и обработка ошибок",
    version="1.0.0",
)


class BookIn(BaseModel):
    title: str = Field(..., examples=["Мастер и Маргарита"])
    author: str = Field(..., examples=["Михаил Булгаков"])
    year: int = Field(..., ge=1450, le=2026, examples=[1967])
    genre: str = Field("other", examples=["novel"])
    price_usd: float = Field(..., gt=0, examples=[12.5])


class Book(BookIn):
    id: int


books_db: dict = {}
current_id = 1


def seed():
    """Начальные данные, чтобы LIST/DETAIL сразу что-то показывали."""
    global current_id
    books_db.clear()
    current_id = 1
    for b in [
        BookIn(title="Мастер и Маргарита", author="Михаил Булгаков", year=1967, genre="novel", price_usd=12.5),
        BookIn(title="Джамиля", author="Чингиз Айтматов", year=1958, genre="novel", price_usd=8.0),
        BookIn(title="Чистый код", author="Роберт Мартин", year=2008, genre="it", price_usd=30.0),
    ]:
        create_book(b)


# ---------- "внешний" сервис курсов валют ----------
class ExternalServiceError(Exception):
    pass


class ExternalServiceTimeout(Exception):
    pass


def fetch_usd_to_kgs_rate() -> float:
    """Имитация запроса к внешнему сервису курсов валют."""
    return 87.45


# ---------- обработка ошибок ----------
@app.exception_handler(ExternalServiceError)
def external_error_handler(request: Request, exc: ExternalServiceError):
    return JSONResponse(status_code=502, content={"detail": "Bad Gateway: внешний сервис курсов недоступен"})


@app.exception_handler(ExternalServiceTimeout)
def external_timeout_handler(request: Request, exc: ExternalServiceTimeout):
    return JSONResponse(status_code=504, content={"detail": "Gateway Timeout: внешний сервис не ответил"})


@app.exception_handler(Exception)
def unhandled_error_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Внутренняя ошибка сервера"})


# ---------- LIST / DETAIL ----------
@app.get("/books", response_model=list[Book], summary="LIST: список книг")
def list_books(genre: Optional[str] = None, limit: int = 100):
    if limit < 1:
        raise HTTPException(status_code=400, detail="limit должен быть больше 0")
    result = list(books_db.values())
    if genre:
        result = [b for b in result if b["genre"] == genre]
    return result[:limit]


@app.get("/books/{book_id}", response_model=Book, summary="DETAIL: одна книга")
def get_book(book_id: int):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    return books_db[book_id]


# ---------- CRUD ----------
@app.post("/books", response_model=Book, status_code=201, summary="Добавить книгу")
def create_book(book: BookIn):
    global current_id
    if not book.title.strip() or not book.author.strip():
        raise HTTPException(status_code=400, detail="Название и автор не могут быть пустыми")
    for b in books_db.values():
        if b["title"] == book.title and b["author"] == book.author:
            raise HTTPException(status_code=409, detail="Такая книга уже есть")
    new_book = {"id": current_id, **book.model_dump()}
    books_db[current_id] = new_book
    current_id += 1
    return new_book


@app.put("/books/{book_id}", response_model=Book, summary="Обновить книгу")
def update_book(book_id: int, book: BookIn):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    books_db[book_id] = {"id": book_id, **book.model_dump()}
    return books_db[book_id]


@app.delete("/books/{book_id}", status_code=204, summary="Удалить книгу")
def delete_book(book_id: int):
    if book_id not in books_db:
        raise HTTPException(status_code=404, detail="Книга не найдена")
    del books_db[book_id]


# ---------- эндпоинт с внешним сервисом (502 / 504) ----------
@app.get("/books/{book_id}/price-kgs", summary="Цена книги в сомах (через внешний сервис)")
def book_price_kgs(book_id: int):
    book = get_book(book_id)
    rate = fetch_usd_to_kgs_rate()
    return {"id": book_id, "price_usd": book["price_usd"], "price_kgs": round(book["price_usd"] * rate, 2)}


seed()

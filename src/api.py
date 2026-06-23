"""Тонкий клиент к REST ISS ALGOPACK.

Отвечает только за HTTP: подставить ключ, сходить за данными,
обработать постраничную выдачу ISS. Бизнес-логики тут нет.
"""
import time
from typing import Any, Iterator

import requests

from .config import BASE_URL, require_apikey

MAX_RETRIES = 4


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {require_apikey()}"}


def get_json(path: str, params: dict[str, Any] | None = None) -> dict:
    """Один GET-запрос к ISS, вернуть распарсенный JSON.

    path — часть пути после /iss, например
    "datashop/algopack/eq/obstats.json".

    При сетевых сбоях повторяет запрос с нарастающей паузой.
    """
    url = f"{BASE_URL}/{path.lstrip('/')}"
    last_err: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.get(url, headers=_headers(), params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except (requests.ConnectionError, requests.Timeout) as e:
            last_err = e
            time.sleep(2 ** attempt)  # 1, 2, 4, 8 сек
    raise last_err  # type: ignore[misc]


def iter_pages(
    path: str,
    block: str,
    params: dict[str, Any] | None = None,
    page_size: int = 100,
) -> Iterator[list[dict]]:
    """Пройтись по всем страницам ISS для заданного блока данных.

    ISS отдаёт данные блоками (например "data") с колонками и строками,
    максимум page_size строк за раз. Здесь мы листаем через параметр start,
    пока приходят непустые страницы, и отдаём строки как список словарей.
    """
    params = dict(params or {})
    start = 0
    while True:
        params["start"] = start
        payload = get_json(path, params)

        section = payload.get(block)
        if not section:
            break

        columns = section["columns"]
        rows = section["data"]
        if not rows:
            break

        yield [dict(zip(columns, row)) for row in rows]

        if len(rows) < page_size:
            break
        start += len(rows)

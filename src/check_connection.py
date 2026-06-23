"""Проверка связи: ключ рабочий и данные приходят.

Запуск:  python -m src.check_connection
"""
from .api import get_json


def main() -> None:
    path = "datashop/algopack/eq/obstats.json"
    params = {"date": "2024-10-15"}

    print(f"Запрос: {path} {params}")
    payload = get_json(path, params)

    # У ISS интересующий нас блок обычно называется "data".
    print("Блоки в ответе:", list(payload.keys()))

    data = payload.get("data", {})
    columns = data.get("columns", [])
    rows = data.get("data", [])

    print("Колонки:", columns)
    print("Строк получено:", len(rows))

    if rows:
        print("Первая строка:")
        for col, val in zip(columns, rows[0]):
            print(f"  {col}: {val}")
    else:
        print("Данных нет (возможно, выходной день или нет доступа к модулю).")


if __name__ == "__main__":
    main()

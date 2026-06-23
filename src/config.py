"""Конфигурация проекта: чтение ключа и общие константы."""
from pathlib import Path

from dotenv import load_dotenv
import os

# Корень проекта (на уровень выше src/)
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# Загружаем переменные окружения из .env
load_dotenv(ROOT / ".env")

APIKEY = os.getenv("APIKEY")

# Базовый адрес ISS ALGOPACK
BASE_URL = "https://apim.moex.com/iss"


def require_apikey() -> str:
    """Вернуть ключ или понятно упасть, если его нет."""
    if not APIKEY:
        raise RuntimeError(
            "APIKEY не найден. Проверь, что в файле .env есть строка APIKEY=<твой ключ>"
        )
    return APIKEY

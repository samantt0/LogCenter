"""
Вспомогательные функции, используемые во всех модулях.
"""

from datetime import datetime
from typing import Any, Dict, Optional


def parse_time_str(time_str: str) -> Optional[datetime]:
    """
    Парсит строку "HH:MM:SS" в datetime (дата = сегодня).
    Возвращает None при любой ошибке формата.

    Пример:
        parse_time_str("14:50:09")
        -> datetime(2024, 1, 15, 14, 50, 9)
    """
    try:
        t = datetime.strptime(time_str, "%H:%M:%S")
        today = datetime.now().date()
        return datetime.combine(today, t.time())
    except (ValueError, TypeError):
        return None


def safe_get(d: Dict[str, Any], key: str, default: Any) -> Any:
    """
    Безопасное получение значения из словаря.
    Возвращает default если ключ отсутствует ИЛИ значение равно None.

    В отличие от dict.get(), защищает от явного None:
        d = {"ph": None}
        d.get("ph", 7.0)    -> None   (стандартный get не помогает)
        safe_get(d, "ph", 7.0) -> 7.0  (наша функция защищает)
    """
    val = d.get(key)
    return default if val is None else val


def safe_elapsed(now: datetime, then: Optional[datetime]) -> float:
    """
    Возвращает количество секунд между now и then.

    Особые случаи:
        - then is None  -> float("inf")  блокировки нет, можно действовать
        - результат < 0 -> 0.0           защита от некорректного времени,
                                          безопаснее подождать лишний цикл
                                          чем дозировать дважды
    """
    if then is None:
        return float("inf")
    elapsed = (now - then).total_seconds()
    return max(0.0, elapsed)
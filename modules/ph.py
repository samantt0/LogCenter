"""
Модуль управления pH раствора.
Управляет дозаторами pH UP и pH DOWN.
"""

from typing import Any, Dict, List

from ..utils import parse_time_str, safe_get, safe_elapsed


def evaluate_ph(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Анализирует pH и при необходимости включает дозаторы коррекции.

    Логика:
        1. Если идёт перемешивание после предыдущей дозы — ждём
        2. Если pH < ph_up_threshold   → включаем pH UP на один цикл
        3. Если pH > ph_down_threshold → включаем pH DOWN на один цикл
        4. После дозирования запускаем таймер перемешивания

    Входные данные из sensor_data:
        "ph"   (float) — текущий pH раствора
        "time" (str)   — текущее время "HH:MM:SS"

    Читает/пишет:
        state["solution"]["last_dose_time"] — момент последней дозы
        (общий с модулем EC — обеспечивает взаимную блокировку)

    Управляет выходами:
        ph_up   (bool)
        ph_down (bool)
    """
    outputs:  Dict[str, bool] = {"ph_up": False, "ph_down": False}
    errors:   List[str] = []
    statuses: List[str] = []

    # Парсинг времени
    time_str = safe_get(sensor_data, "time", "00:00:00")
    now = parse_time_str(time_str)
    if now is None:
        errors.append(f"pH: некорректный формат времени: {time_str!r}")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Безопасное получение pH
    current_ph = safe_get(sensor_data, "ph", None)
    if current_ph is None:
        errors.append("pH: нет данных от датчика pH")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    sol = state["solution"]

    # Предупреждение о значительном отклонении от цели
    target_ph = config.get("ph_target", 6.2)
    max_dev   = config.get("ph_protection_max_deviation", 0.8)
    if abs(current_ph - target_ph) > max_dev:
        errors.append(
            f"Отклонение pH: {current_ph:.2f} "
            f"(цель {target_ph} ± {max_dev})"
        )

    # Блокировка дозирования во время перемешивания
    mixing_time_sec = config.get("mixing_time_sec", 600)
    elapsed = safe_elapsed(now, sol["last_dose_time"])

    if elapsed < mixing_time_sec:
        remaining = int(mixing_time_sec - elapsed)
        statuses.append(
            f"Перемешивание (осталось {remaining} с) — pH заблокирован"
        )
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Корректировка pH
    ph_up_thr   = config.get("ph_up_threshold",  5.9)
    ph_down_thr = config.get("ph_down_threshold", 6.5)

    if current_ph < ph_up_thr:
        outputs["ph_up"] = True
        sol["last_dose_time"] = now
        statuses.append(
            f"pH {current_ph:.2f} < {ph_up_thr} → pH UP включён"
        )
    elif current_ph > ph_down_thr:
        outputs["ph_down"] = True
        sol["last_dose_time"] = now
        statuses.append(
            f"pH {current_ph:.2f} > {ph_down_thr} → pH DOWN включён"
        )
    else:
        statuses.append(
            f"pH {current_ph:.2f} в норме [{ph_up_thr} – {ph_down_thr}]"
        )

    return {"outputs": outputs, "state": state,
            "errors": errors, "status": statuses}
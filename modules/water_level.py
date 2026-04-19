"""
Модуль управления уровнем воды в баке.
Реализован как конечный автомат с подтверждением и задержками.
"""

from datetime import timedelta
from typing import Any, Dict, List

from ..utils import parse_time_str, safe_get, safe_elapsed


def evaluate_water_level(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управляет доливом воды при низком уровне в баке.

    Логика (конечный автомат):
        idle        — ожидание низкого уровня
        confirming  — подтверждаем что уровень действительно низкий
        before_fill — задержка перед доливом (стабилизация)
        filling     — долив включён
        after_fill  — пауза после долива (перемешивание, стабилизация)

    Входные данные из sensor_data:
        "water_level" (str) — "low" | "normal" | "high"
        "time"        (str) — "HH:MM:SS"

    Читает/пишет:
        state["water_level"] — изолированный под-словарь конечного автомата

    Управляет выходами:
        water_fill (bool) — имеет ПРИОРИТЕТ над модулем EC
    """
    cfg = config.get("water_level", {})
    fill_duration   = cfg.get("fill_duration_sec",     15)
    confirmation_td = timedelta(minutes=cfg.get("confirmation_time_min",  3))
    delay_before_td = timedelta(minutes=cfg.get("delay_before_fill_min",  2))
    delay_after_td  = timedelta(minutes=cfg.get("delay_after_fill_min",   5))

    time_str = safe_get(sensor_data, "time", "00:00:00")
    now = parse_time_str(time_str)
    if now is None:
        return {
            "outputs": {"water_fill": False},
            "state":   state,
            "errors":  [f"water_level: некорректный формат времени: {time_str!r}"],
            "status":  [],
        }

    water_level = safe_get(sensor_data, "water_level", "normal")
    wl          = state["water_level"]

    outputs:  Dict[str, bool] = {"water_fill": False}
    errors:   List[str] = []
    statuses: List[str] = []

    # Сброс при нормальном/высоком уровне
    if water_level in ("normal", "high"):
        wl["phase"]       = "idle"
        wl["low_since"]   = None
        wl["phase_start"] = None
        wl["fill_start"]  = None
        statuses.append("Уровень воды в норме")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Уровень низкий — запускаем автомат
    if wl["low_since"] is None:
        wl["low_since"] = now
        wl["phase"]     = "confirming"

    phase = wl["phase"]

    if phase in ("confirming", "idle"):
        elapsed = safe_elapsed(now, wl["low_since"])
        if elapsed >= confirmation_td.total_seconds():
            wl["phase"]       = "before_fill"
            wl["phase_start"] = now
            statuses.append("Низкий уровень подтверждён — ожидание перед доливом")
        else:
            remaining = int(confirmation_td.total_seconds() - elapsed)
            statuses.append(
                f"Подтверждение низкого уровня (осталось {remaining} с)"
            )

    elif phase == "before_fill":
        elapsed = safe_elapsed(now, wl["phase_start"])
        if elapsed >= delay_before_td.total_seconds():
            wl["phase"]      = "filling"
            wl["fill_start"] = now
            outputs["water_fill"] = True
            statuses.append("Долив воды включён")
        else:
            remaining = int(delay_before_td.total_seconds() - elapsed)
            statuses.append(f"Ожидание перед доливом (осталось {remaining} с)")

    elif phase == "filling":
        elapsed = safe_elapsed(now, wl["fill_start"])
        if elapsed >= fill_duration:
            wl["phase"]       = "after_fill"
            wl["phase_start"] = now
            statuses.append("Долив завершён — пауза после долива")
        else:
            outputs["water_fill"] = True
            remaining = int(fill_duration - elapsed)
            statuses.append(f"Идёт долив воды (осталось {remaining} с)")

    elif phase == "after_fill":
        elapsed = safe_elapsed(now, wl["phase_start"])
        if elapsed >= delay_after_td.total_seconds():
            wl["phase"]       = "idle"
            wl["low_since"]   = None
            wl["phase_start"] = None
            wl["fill_start"]  = None
            statuses.append("Цикл долива завершён")
        else:
            remaining = int(delay_after_td.total_seconds() - elapsed)
            statuses.append(f"Пауза после долива (осталось {remaining} с)")

    return {"outputs": outputs, "state": state,
            "errors": errors, "status": statuses}
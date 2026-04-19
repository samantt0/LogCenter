"""
Модуль управления температурой воздуха и раствора.
Устройства: чиллер, кондиционер, обогрев.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from ..utils import parse_time_str, safe_get, safe_elapsed


def _hysteresis_control(
    current_value: float,
    on_threshold: float,
    off_threshold: float,
    is_on: bool,
    device_state: Dict[str, Any],
    work_max: float,
    pause_min: float,
    current_time: datetime,
    inverted: bool = False,
) -> Tuple[bool, Dict[str, Any], Optional[str]]:
    """
    Гистерезисное управление устройством с таймерами работы и паузы.

    Аргументы:
        current_value  — текущее показание датчика
        on_threshold   — порог включения
        off_threshold  — порог выключения
        is_on          — текущее состояние устройства
        device_state   — изменяемый словарь состояния {"work_start", "off_start"}
        work_max       — максимальное время непрерывной работы (минуты)
        pause_min      — минимальная пауза между включениями (минуты)
        current_time   — datetime текущего момента
        inverted       — инвертировать логику (для обогрева: вкл при низкой T)

    Возвращает:
        (новое_состояние, обновлённый_device_state, сообщение_ошибки_или_None)
    """
    new_is_on = is_on
    error: Optional[str] = None

    # Гистерезис
    if not inverted:
        if current_value >= on_threshold:
            new_is_on = True
        elif current_value <= off_threshold:
            new_is_on = False
    else:
        if current_value <= on_threshold:
            new_is_on = True
        elif current_value >= off_threshold:
            new_is_on = False

    # Попытка включить — проверяем паузу после предыдущего выключения
    if new_is_on and not is_on:
        if device_state["off_start"] is not None:
            pause_elapsed = safe_elapsed(current_time, device_state["off_start"])
            if pause_elapsed < pause_min * 60:
                new_is_on = False
                remaining = int(pause_min * 60 - pause_elapsed)
                error = f"Пауза (осталось {remaining} с)"
            else:
                device_state["work_start"] = current_time
                device_state["off_start"]  = None
        else:
            device_state["work_start"] = current_time

    # Выключение — фиксируем момент для отсчёта паузы
    if not new_is_on and is_on:
        device_state["off_start"]  = current_time
        device_state["work_start"] = None

    # Принудительное выключение по таймауту работы
    if new_is_on and device_state["work_start"] is not None:
        worked = safe_elapsed(current_time, device_state["work_start"])
        if worked > work_max * 60:
            new_is_on = False
            device_state["off_start"]  = current_time
            device_state["work_start"] = None
            error = f"Таймаут {work_max} мин"

    return new_is_on, device_state, error


def evaluate_temperature(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление температурой воздуха и раствора.

    Входные данные из sensor_data:
        "temp_air"      (float) — температура воздуха °C
        "temp_solution" (float) — температура раствора °C
        "time"          (str)   — "HH:MM:SS"

    Читает/пишет:
        state["temperature"] — состояние чиллера, кондиционера, обогрева

    Управляет выходами:
        chiller     (bool) — охлаждение раствора
        conditioner (bool) — охлаждение воздуха
        heater      (bool) — обогрев воздуха
    """
    errors:   List[str] = []
    statuses: List[str] = []

    time_str = safe_get(sensor_data, "time", "00:00:00")
    now = parse_time_str(time_str)
    if now is None:
        errors.append(f"temperature: некорректный формат времени: {time_str!r}")
        now = datetime.now()

    temp_air      = safe_get(sensor_data, "temp_air",      None)
    temp_solution = safe_get(sensor_data, "temp_solution", None)

    if temp_air is None:
        errors.append("temperature: нет данных temp_air")
    if temp_solution is None:
        errors.append("temperature: нет данных temp_solution")

    if temp_air is None or temp_solution is None:
        return {
            "outputs": {"chiller": False, "conditioner": False, "heater": False},
            "state":   state,
            "errors":  errors,
            "status":  ["Ошибка датчиков — температурные устройства выключены"],
        }

    t = state["temperature"]

    # Чиллер — охлаждение раствора
    chiller_cfg = config.get("chiller", {})
    chiller_on, t["chiller"], err = _hysteresis_control(
        temp_solution,
        chiller_cfg.get("on_threshold",  23.0),
        chiller_cfg.get("off_threshold", 20.0),
        t["chiller"]["is_on"],
        t["chiller"],
        chiller_cfg.get("work_max",  20.0),
        chiller_cfg.get("pause_min", 10.0),
        now, inverted=False,
    )
    t["chiller"]["is_on"] = chiller_on
    if err:
        errors.append(f"Чиллер: {err}")

    # Кондиционер — охлаждение воздуха
    cond_cfg = config.get("conditioner", {})
    cond_on, t["conditioner"], err = _hysteresis_control(
        temp_air,
        cond_cfg.get("on_threshold",  27.0),
        cond_cfg.get("off_threshold", 25.0),
        t["conditioner"]["is_on"],
        t["conditioner"],
        cond_cfg.get("work_max",  20.0),
        cond_cfg.get("pause_min", 10.0),
        now, inverted=False,
    )
    t["conditioner"]["is_on"] = cond_on
    if err:
        errors.append(f"Кондиционер: {err}")

    # Обогрев — инвертированная логика (вкл при низкой температуре)
    heater_cfg = config.get("heater", {})
    heater_on, t["heater"], err = _hysteresis_control(
        temp_air,
        heater_cfg.get("on_threshold",  18.0),
        heater_cfg.get("off_threshold", 20.0),
        t["heater"]["is_on"],
        t["heater"],
        heater_cfg.get("work_max",  30.0),
        heater_cfg.get("pause_min", 10.0),
        now, inverted=True,
    )
    t["heater"]["is_on"] = heater_on
    if err:
        errors.append(f"Обогрев: {err}")

    statuses = [
        f"Воздух: {temp_air}°C | Раствор: {temp_solution}°C",
        f"Чиллер: {'ВКЛ' if chiller_on else 'ВЫКЛ'} | "
        f"Кондиционер: {'ВКЛ' if cond_on else 'ВЫКЛ'} | "
        f"Обогрев: {'ВКЛ' if heater_on else 'ВЫКЛ'}",
    ]

    return {
        "outputs": {
            "chiller":     chiller_on,
            "conditioner": cond_on,
            "heater":      heater_on,
        },
        "state":  state,
        "errors": errors,
        "status": statuses,
    }
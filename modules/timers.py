"""
Модуль управления устройствами по расписанию.
Устройства: свет, полив, таймеры 1–6.
"""

from datetime import datetime, time as dtime
from typing import Any, Dict, List

from ..utils import safe_get


def evaluate_timers(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Включает/выключает устройства по временному расписанию.

    Поддерживает ночные интервалы (например 22:00 – 06:00),
    когда время включения позже времени выключения.

    Входные данные из sensor_data:
        "time" (str) — текущее время "HH:MM:SS"

    Конфиг (под ключом "timers"):
        Каждое устройство:
            "mode":         "schedule" | "off"
            "schedule_on":  "HH:MM:SS"
            "schedule_off": "HH:MM:SS"

    Не пишет в state (модуль stateless — решения только по текущему времени).

    Управляет выходами:
        light    (bool)
        watering (bool)
        timer_1 .. timer_6 (bool)
    """
    errors:   List[str] = []
    statuses: List[str] = []
    outputs:  Dict[str, bool] = {}

    device_keys = ["light", "watering"] + [f"timer_{i}" for i in range(1, 7)]

    time_str = safe_get(sensor_data, "time", "00:00:00")
    try:
        now: dtime = datetime.strptime(time_str, "%H:%M:%S").time()
    except (ValueError, TypeError):
        errors.append(f"timers: некорректный формат времени: {time_str!r}")
        return {
            "outputs": {k: False for k in device_keys},
            "state":   state,
            "errors":  errors,
            "status":  ["Ошибка времени — все таймеры выключены"],
        }

    timers_cfg: Dict[str, Any] = config.get("timers", {})

    for key in device_keys:
        device_cfg = timers_cfg.get(key, {})
        mode       = device_cfg.get("mode", "off")

        if mode == "off":
            outputs[key] = False
            statuses.append(f"{key}: ВЫКЛ (режим off)")
            continue

        if mode == "schedule":
            on_str  = device_cfg.get("schedule_on",  "00:00:00")
            off_str = device_cfg.get("schedule_off", "00:00:00")
            try:
                t_on  = datetime.strptime(on_str,  "%H:%M:%S").time()
                t_off = datetime.strptime(off_str, "%H:%M:%S").time()
            except (ValueError, TypeError):
                errors.append(
                    f"{key}: некорректное расписание "
                    f"({on_str!r} – {off_str!r})"
                )
                outputs[key] = False
                continue

            # Обычный интервал:  on <= off  (07:00 – 22:00)
            # Ночной интервал:   on >  off  (22:00 – 06:00)
            if t_on <= t_off:
                is_active = t_on <= now < t_off
            else:
                is_active = now >= t_on or now < t_off

            outputs[key] = is_active
            statuses.append(
                f"{key}: {'ВКЛ' if is_active else 'ВЫКЛ'} "
                f"({on_str} – {off_str})"
            )
            continue

        # Неизвестный режим — безопасно выключаем
        errors.append(f"{key}: неизвестный режим {mode!r} — выключено")
        outputs[key] = False

    return {
        "outputs": outputs,
        "state":   state,
        "errors":  errors,
        "status":  statuses,
    }
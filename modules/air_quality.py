"""
Модуль управления качеством воздуха.
Устройства: осушитель, увлажнитель, вытяжка (по T и H), CO2-клапан.
"""

import random
from datetime import datetime, timedelta
from typing import Any, Dict, List

from ..utils import parse_time_str, safe_get, safe_elapsed


def _hysteresis_control(
    current_value: float,
    on_threshold: float,
    off_threshold: float,
    device_state: Dict[str, Any],
    current_time: datetime,
    min_work_time: int,
    max_work_time: int,
    min_pause_time: int,
    invert_logic: bool = False,
) -> bool:
    """
    Гистерезисное управление с таймерами и случайной длительностью цикла.

    Случайная длительность в диапазоне [min_work_time, max_work_time]
    предотвращает одновременное включение/выключение нескольких устройств
    (рассинхронизация циклов).

    Аргументы:
        device_state   — изолированный словарь состояния устройства
                         (из state["air"][device_key])
        invert_logic   — True для устройств с обратной логикой:
                         увлажнитель (вкл при низкой H),
                         CO2-клапан  (вкл при низком CO2)
    """
    dev = device_state

    # Защита холодного старта: устройство помечено как включённое,
    # но время включения не записано
    if dev["is_on"] and dev["last_switched_on"] is None:
        dev["last_switched_on"] = current_time

    work_min = min(min_work_time, max_work_time)
    work_max = max(min_work_time, max_work_time)

    def should_turn_on() -> bool:
        return (current_value <= on_threshold
                if invert_logic
                else current_value >= on_threshold)

    def should_turn_off() -> bool:
        return (current_value >= off_threshold
                if invert_logic
                else current_value <= off_threshold)

    if dev["is_on"]:
        worked = safe_elapsed(current_time, dev["last_switched_on"])

        # Не выключаем раньше минимального времени работы
        if worked < timedelta(minutes=work_min).total_seconds():
            return True

        # Выключаем по истечении запланированного времени
        if (dev["planned_work_duration"] is not None
                and worked >= dev["planned_work_duration"].total_seconds()):
            dev["is_on"]                 = False
            dev["last_switched_off"]     = current_time
            dev["planned_work_duration"] = None
            return False

        # Выключаем по достижению off-порога (гистерезис)
        if should_turn_off():
            dev["is_on"]                 = False
            dev["last_switched_off"]     = current_time
            dev["planned_work_duration"] = None
            return False

        return True

    else:
        # Не включаем раньше окончания паузы
        if dev["last_switched_off"] is not None:
            paused = safe_elapsed(current_time, dev["last_switched_off"])
            if paused < timedelta(minutes=min_pause_time).total_seconds():
                return False

        # Включаем по достижению on-порога (гистерезис)
        if should_turn_on():
            dev["is_on"]                 = True
            dev["last_switched_on"]      = current_time
            dev["planned_work_duration"] = timedelta(
                minutes=random.randint(work_min, work_max)
            )
            return True

        return False


def evaluate_air_quality(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление качеством воздуха в теплице.

    Вытяжка работает по OR-логике: включается если сработал
    хотя бы один триггер (по температуре ИЛИ по влажности).

    Входные данные из sensor_data:
        "humidity" (float) — влажность воздуха %
        "temp_air" (float) — температура воздуха °C
        "co2"      (float) — уровень CO2 ppm
        "time"     (str)   — "HH:MM:SS"

    Читает/пишет:
        state["air"] — изолированный под-словарь для каждого устройства

    Управляет выходами:
        dehumidifier (bool) — осушитель
        humidifier   (bool) — увлажнитель
        exhaust      (bool) — вытяжка (OR по T и H)
        co2_valve    (bool) — подача CO2
    """
    errors:   List[str] = []
    statuses: List[str] = []

    time_str = safe_get(sensor_data, "time", "00:00:00")
    now = parse_time_str(time_str)
    if now is None:
        errors.append(f"air_quality: некорректный формат времени: {time_str!r}")
        now = datetime.now()

    humidity = safe_get(sensor_data, "humidity", None)
    temp_air = safe_get(sensor_data, "temp_air", None)
    co2      = safe_get(sensor_data, "co2",      None)

    for key, val in [("humidity", humidity),
                     ("temp_air", temp_air),
                     ("co2",      co2)]:
        if val is None:
            errors.append(f"air_quality: нет данных от датчика {key!r}")

    air = state["air"]

    # Осушитель (прямая логика: вкл при высокой влажности)
    dehumidifier_on = False
    if humidity is not None:
        cfg = config.get("dehumidifier", {})
        dehumidifier_on = _hysteresis_control(
            humidity,
            cfg.get("on_threshold",  75),
            cfg.get("off_threshold", 65),
            air["dehumidifier"], now,
            cfg.get("work_min", 10),
            cfg.get("work_max", 20),
            cfg.get("pause_min", 10),
        )
    statuses.append(f"Осушитель: {'ВКЛ' if dehumidifier_on else 'ВЫКЛ'}")

    # Увлажнитель (инвертированная: вкл при низкой влажности)
    humidifier_on = False
    if humidity is not None:
        cfg = config.get("humidifier", {})
        humidifier_on = _hysteresis_control(
            humidity,
            cfg.get("on_threshold",  50),
            cfg.get("off_threshold", 60),
            air["humidifier"], now,
            cfg.get("work_min", 10),
            cfg.get("work_max", 20),
            cfg.get("pause_min", 10),
            invert_logic=True,
        )
    statuses.append(f"Увлажнитель: {'ВКЛ' if humidifier_on else 'ВЫКЛ'}")

    # Вытяжка по температуре
    exhaust_by_temp = False
    if temp_air is not None:
        cfg = config.get("exhaust_by_temp", {})
        exhaust_by_temp = _hysteresis_control(
            temp_air,
            cfg.get("on_threshold",  28),
            cfg.get("off_threshold", 26),
            air["exhaust_temp"], now,
            cfg.get("work_min", 10),
            cfg.get("work_max", 20),
            cfg.get("pause_min",  5),
        )

    # Вытяжка по влажности
    exhaust_by_humidity = False
    if humidity is not None:
        cfg = config.get("exhaust_by_humidity", {})
        exhaust_by_humidity = _hysteresis_control(
            humidity,
            cfg.get("on_threshold",  75),
            cfg.get("off_threshold", 65),
            air["exhaust_humidity"], now,
            cfg.get("work_min", 10),
            cfg.get("work_max", 20),
            cfg.get("pause_min",  5),
        )

    # OR-логика вытяжки
    exhaust_on = exhaust_by_temp or exhaust_by_humidity
    statuses.append(
        f"Вытяжка: {'ВКЛ' if exhaust_on else 'ВЫКЛ'} "
        f"(по T: {exhaust_by_temp}, по H: {exhaust_by_humidity})"
    )

    # CO2-клапан (инвертированная: вкл когда CO2 мало)
    co2_on = False
    if co2 is not None:
        cfg = config.get("co2", {})
        co2_on = _hysteresis_control(
            co2,
            cfg.get("on_threshold",   900),
            cfg.get("off_threshold", 1200),
            air["co2_valve"], now,
            cfg.get("work_min",  5),
            cfg.get("work_max", 15),
            cfg.get("pause_min", 10),
            invert_logic=True,
        )
    statuses.append(f"CO2-клапан: {'ВКЛ' if co2_on else 'ВЫКЛ'}")

    return {
        "outputs": {
            "dehumidifier": dehumidifier_on,
            "humidifier":   humidifier_on,
            "exhaust":      exhaust_on,
            "co2_valve":    co2_on,
        },
        "state":  state,
        "errors": errors,
        "status": statuses,
    }
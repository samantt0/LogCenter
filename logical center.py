"""
logical center.py
Библиотека управления умной теплицей для выращивания томатов.
"""

import random
from datetime import datetime, timedelta, time as dtime
from typing import Any, Dict, List, Optional, Tuple


# ===========================================================================
# АГРОНОМИЧЕСКИЕ ПРОФИЛИ ТОМАТА
# ===========================================================================

TOMATO_CRITICAL_LIMITS = {
    "ph_min":            5.5,
    "ph_max":            7.0,
    "ec_min":            1.5,
    "ec_max":            5.0,
    "temp_solution_min": 14.0,
    "temp_solution_max": 26.0,
    "temp_air_min":      14.0,
    "temp_air_max":      32.0,
    "humidity_min":      40.0,
    "humidity_max":      90.0,
    "co2_min":           400,
    "co2_max":           2000,
}

TOMATO_GROWTH_PROFILES = {
    "seedling": {
        "description":             "Рассада (0–21 день)",
        "ph_target":               6.2,
        "ph_up_threshold":         6.0,
        "ph_down_threshold":       6.5,
        "ec_fertilizer_threshold": 1.2,
        "ec_dilution_threshold":   1.8,
        "temp_air_day":            24.0,
        "temp_air_night":          20.0,
        "temp_solution":           22.0,
        "humidity_target":         70.0,
        "co2_target":              800,
        "light_on":                "06:00:00",
        "light_off":               "22:00:00",
    },
    "vegetative": {
        "description":             "Вегетация (21–60 день)",
        "ph_target":               6.2,
        "ph_up_threshold":         5.9,
        "ph_down_threshold":       6.5,
        "ec_fertilizer_threshold": 2.0,
        "ec_dilution_threshold":   3.0,
        "temp_air_day":            24.0,
        "temp_air_night":          18.0,
        "temp_solution":           20.0,
        "humidity_target":         65.0,
        "co2_target":              1000,
        "light_on":                "06:00:00",
        "light_off":               "22:00:00",
    },
    "flowering": {
        "description":             "Цветение (60–90 день)",
        "ph_target":               6.2,
        "ph_up_threshold":         5.9,
        "ph_down_threshold":       6.5,
        "ec_fertilizer_threshold": 2.5,
        "ec_dilution_threshold":   3.5,
        "temp_air_day":            23.0,
        "temp_air_night":          16.0,
        "temp_solution":           20.0,
        "humidity_target":         60.0,
        "co2_target":              1200,
        "light_on":                "07:00:00",
        "light_off":               "21:00:00",
    },
    "fruiting": {
        "description":             "Плодоношение (90+ день)",
        "ph_target":               6.3,
        "ph_up_threshold":         6.0,
        "ph_down_threshold":       6.5,
        "ec_fertilizer_threshold": 3.0,
        "ec_dilution_threshold":   4.0,
        "temp_air_day":            24.0,
        "temp_air_night":          17.0,
        "temp_solution":           20.0,
        "humidity_target":         65.0,
        "co2_target":              1200,
        "light_on":                "07:00:00",
        "light_off":               "21:00:00",
    },
}


def get_tomato_config(growth_stage: str = "vegetative") -> Dict[str, Any]:
    """Возвращает конфиг под стадию роста томата."""
    if growth_stage not in TOMATO_GROWTH_PROFILES:
        raise ValueError(
            f"Неизвестная стадия: {growth_stage!r}. "
            f"Доступные: {list(TOMATO_GROWTH_PROFILES.keys())}"
        )
    p = TOMATO_GROWTH_PROFILES[growth_stage]
    return {
        # pH
        "ph_target":                   p["ph_target"],
        "ph_up_threshold":             p["ph_up_threshold"],
        "ph_down_threshold":           p["ph_down_threshold"],
        "ph_protection_max_deviation": 0.8,
        # Единое время перемешивания в СЕКУНДАХ для pH и EC
        "mixing_time_sec":             600,
        # EC
        "ec": {
            "ec_fertilizer_threshold":     p["ec_fertilizer_threshold"],
            "ec_dilution_threshold":       p["ec_dilution_threshold"],
            "ec_fertilizer_dose_sec":      2.0,
            "ec_dilution_dose_sec":        2.0,
            "proportion_b_to_a":           1.0,
            "proportion_c_to_a":           0.5,
            "ec_protection_deviation_pct": 25.0,
        },
        # Уровень воды
        "water_level": {
            "fill_duration_sec":     15,
            "confirmation_time_min":  3,
            "delay_before_fill_min":  2,
            "delay_after_fill_min":   5,
        },
        # Температура
        "chiller": {
            "on_threshold":  23.0,
            "off_threshold": 20.0,
            "work_max":      20.0,
            "pause_min":     10.0,
        },
        "conditioner": {
            "on_threshold":  27.0,
            "off_threshold": 25.0,
            "work_max":      20.0,
            "pause_min":     10.0,
        },
        "heater": {
            "on_threshold":  18.0,
            "off_threshold": 20.0,
            "work_max":      30.0,
            "pause_min":     10.0,
        },
        # Воздух
        "dehumidifier": {
            "on_threshold":  75,
            "off_threshold": 65,
            "work_min":      10,
            "work_max":      20,
            "pause_min":     10,
        },
        "humidifier": {
            "on_threshold":  50,
            "off_threshold": 60,
            "work_min":      10,
            "work_max":      20,
            "pause_min":     10,
        },
        "exhaust_by_temp": {
            "on_threshold":  28,
            "off_threshold": 26,
            "work_min":      10,
            "work_max":      20,
            "pause_min":      5,
        },
        "exhaust_by_humidity": {
            "on_threshold":  75,
            "off_threshold": 65,
            "work_min":      10,
            "work_max":      20,
            "pause_min":      5,
        },
        "co2": {
            "on_threshold":   900,
            "off_threshold": 1200,
            "work_min":        5,
            "work_max":       15,
            "pause_min":      10,
        },
        # Таймеры
        "timers": {
            "light":    {"mode": "schedule",
                         "schedule_on": p["light_on"],
                         "schedule_off": p["light_off"]},
            "watering": {"mode": "schedule",
                         "schedule_on": "07:00:00",
                         "schedule_off": "21:00:00"},
            "timer_1":  {"mode": "off"},
            "timer_2":  {"mode": "off"},
            "timer_3":  {"mode": "off"},
            "timer_4":  {"mode": "off"},
            "timer_5":  {"mode": "off"},
            "timer_6":  {"mode": "off"},
        },
        # Критические лимиты
        "critical_limits": TOMATO_CRITICAL_LIMITS,
        # Мета
        "_growth_stage":        growth_stage,
        "_profile_description": p["description"],
    }


def get_default_config() -> Dict[str, Any]:
    """Алиас: конфиг вегетативной стадии томата."""
    return get_tomato_config("vegetative")


def get_initial_state() -> Dict[str, Any]:
    """
    Возвращает полностью инициализированное начальное состояние.
    Все модули имеют изолированные под-словари.
    """
    return {
        # Общий раствор (pH + EC)
        "solution": {
            "last_dose_time":        None,
            "ec_pumps_active_until": None,
            "active_pumps":          {},
        },
        # Уровень воды
        "water_level": {
            "phase":       "idle",
            "low_since":   None,
            "phase_start": None,
            "fill_start":  None,
        },
        # Температура
        "temperature": {
            "chiller":     {"is_on": False, "work_start": None, "off_start": None},
            "conditioner": {"is_on": False, "work_start": None, "off_start": None},
            "heater":      {"is_on": False, "work_start": None, "off_start": None},
        },
        # Воздух
        "air": {
            "dehumidifier":     {"is_on": False, "last_switched_on": None,
                                 "last_switched_off": None, "planned_work_duration": None},
            "humidifier":       {"is_on": False, "last_switched_on": None,
                                 "last_switched_off": None, "planned_work_duration": None},
            "exhaust_temp":     {"is_on": False, "last_switched_on": None,
                                 "last_switched_off": None, "planned_work_duration": None},
            "exhaust_humidity": {"is_on": False, "last_switched_on": None,
                                 "last_switched_off": None, "planned_work_duration": None},
            "co2_valve":        {"is_on": False, "last_switched_on": None,
                                 "last_switched_off": None, "planned_work_duration": None},
        },
    }


# ===========================================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ===========================================================================

def _parse_time_str(time_str: str) -> Optional[datetime]:
    """
    Парсит строку "HH:MM:SS" в datetime (дата = сегодня).
    Возвращает None при любой ошибке.
    """
    try:
        t = datetime.strptime(time_str, "%H:%M:%S")
        today = datetime.now().date()
        return datetime.combine(today, t.time())
    except (ValueError, TypeError):
        return None


def _safe_get(d: Dict[str, Any], key: str, default: Any) -> Any:
    """
    Безопасное получение значения из словаря.
    Возвращает default если ключ отсутствует ИЛИ значение None.
    Исправляет ограничение dict.get(), которое не защищает от явного None.
    """
    val = d.get(key)
    return default if val is None else val


def _safe_elapsed(now: datetime, then: Optional[datetime]) -> float:
    """
    Возвращает количество секунд между now и then.
    Защита: если разница отрицательная (некорректные данные времени)
    — возвращает 0, что означает 'прошло 0 секунд' (блокировка активна).
    Это безопасное поведение: лучше подождать лишний цикл,
    чем дозировать дважды.
    """
    if then is None:
        return float("inf")  # если метки нет — блокировки нет
    elapsed = (now - then).total_seconds()
    return max(0.0, elapsed)  # отрицательное время → 0


def check_critical_limits(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
) -> List[str]:
    """
    Проверяет критические границы параметров.
    Возвращает список критических ошибок (пустой = всё в норме).
    Вызывается первым в run_cycle.
    """
    limits = config.get("critical_limits", TOMATO_CRITICAL_LIMITS)
    errors: List[str] = []

    checks = [
        ("ph",            limits["ph_min"],            limits["ph_max"],
         "pH раствора",          "ед."),
        ("ec",            limits["ec_min"],            limits["ec_max"],
         "EC раствора",          "мСм/см"),
        ("temp_solution", limits["temp_solution_min"], limits["temp_solution_max"],
         "Температура раствора", "°C"),
        ("temp_air",      limits["temp_air_min"],      limits["temp_air_max"],
         "Температура воздуха",  "°C"),
        ("humidity",      limits["humidity_min"],       limits["humidity_max"],
         "Влажность",            "%"),
        ("co2",           limits["co2_min"],            limits["co2_max"],
         "CO2",                  "ppm"),
    ]

    for key, low, high, label, unit in checks:
        val = _safe_get(sensor_data, key, None)
        if val is None:
            errors.append(f"КРИТИЧНО: нет данных от датчика [{label}]")
            continue
        if val < low:
            errors.append(
                f"КРИТИЧНО [{label}]: {val} {unit} "
                f"ниже минимума {low} {unit}"
            )
        elif val > high:
            errors.append(
                f"КРИТИЧНО [{label}]: {val} {unit} "
                f"выше максимума {high} {unit}"
            )

    return errors


# ===========================================================================
# МОДУЛЬ 1 — pH
# ===========================================================================

def evaluate_ph(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление pH раствора.

    Читает/пишет: state["solution"]["last_dose_time"]
    Управляет:    ph_up, ph_down
    """
    outputs:  Dict[str, bool] = {"ph_up": False, "ph_down": False}
    errors:   List[str] = []
    statuses: List[str] = []

    # Парсинг времени
    time_str = _safe_get(sensor_data, "time", "00:00:00")
    now = _parse_time_str(time_str)
    if now is None:
        errors.append(f"pH: некорректный формат времени: {time_str!r}")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Безопасное получение pH
    current_ph = _safe_get(sensor_data, "ph", None)
    if current_ph is None:
        errors.append("pH: нет данных от датчика pH")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    sol = state["solution"]

    # Защита pH
    target_ph = config.get("ph_target", 6.2)
    max_dev   = config.get("ph_protection_max_deviation", 0.8)
    if abs(current_ph - target_ph) > max_dev:
        errors.append(
            f"Отклонение pH: {current_ph:.2f} "
            f"(цель {target_ph}±{max_dev})"
        )

    # Блокировка перемешивания
    mixing_time_sec = config.get("mixing_time_sec", 600)
    elapsed = _safe_elapsed(now, sol["last_dose_time"])

    if elapsed < mixing_time_sec:
        remaining = int(mixing_time_sec - elapsed)
        statuses.append(
            f"Перемешивание (осталось {remaining} с) — pH заблокирован"
        )
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Корректировка
    ph_up_thr   = config.get("ph_up_threshold",   5.9)
    ph_down_thr = config.get("ph_down_threshold",  6.5)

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


# ===========================================================================
# МОДУЛЬ 2 — EC
# ===========================================================================

def evaluate_ec(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление EC раствора.

    Читает/пишет: state["solution"]
    Управляет:    fertilizer_a, fertilizer_b, fertilizer_c, water_fill
    """
    outputs: Dict[str, bool] = {
        "fertilizer_a": False,
        "fertilizer_b": False,
        "fertilizer_c": False,
        "water_fill":   False,
    }
    errors:   List[str] = []
    statuses: List[str] = []

    time_str = _safe_get(sensor_data, "time", "00:00:00")
    now = _parse_time_str(time_str)
    if now is None:
        errors.append(f"EC: некорректный формат времени: {time_str!r}")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    ec_val = _safe_get(sensor_data, "ec", None)
    if ec_val is None:
        errors.append("EC: нет данных от датчика EC")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    water_level = _safe_get(sensor_data, "water_level", "normal")
    conf        = config.get("ec", {})
    sol         = state["solution"]

    # Защита EC
    dil_thr  = conf.get("ec_dilution_threshold",   3.0)
    fert_thr = conf.get("ec_fertilizer_threshold", 2.0)
    target_ec = (dil_thr + fert_thr) / 2
    if target_ec > 0:
        deviation = abs(ec_val - target_ec) / target_ec * 100
        prot = conf.get("ec_protection_deviation_pct", 25.0)
        if prot > 0 and deviation > prot:
            errors.append(
                f"EC Protection: отклонение {deviation:.1f}% "
                f"> допустимых {prot}%"
            )

    # Блокировка перемешивания (те же секунды, что и у pH)
    mixing_time_sec = config.get("mixing_time_sec", 600)
    elapsed = _safe_elapsed(now, sol["last_dose_time"])

    if elapsed < mixing_time_sec:
        remaining = int(mixing_time_sec - elapsed)
        statuses.append(
            f"Перемешивание (осталось {remaining} с) — EC заблокирован"
        )
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Активное дозирование (насосы ещё работают)
    pumps_elapsed = _safe_elapsed(now, sol["ec_pumps_active_until"])
    # Если _safe_elapsed вернул inf — pumps_active_until=None → насосы не активны
    # Если вернул 0..X — сравниваем с 0 (активны пока elapsed=0, т.е. until > now)
    if (sol["ec_pumps_active_until"] is not None
            and now < sol["ec_pumps_active_until"]):
        outputs.update(sol["active_pumps"])
        statuses.append("Дозирование реагентов (активно)")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Решение
    dilution_dose   = conf.get("ec_dilution_dose_sec",    2.0)
    fertilizer_dose = conf.get("ec_fertilizer_dose_sec",  2.0)
    prop_b          = conf.get("proportion_b_to_a",        1.0)
    prop_c          = conf.get("proportion_c_to_a",        0.5)

    if ec_val > dil_thr:
        if water_level != "high":
            outputs["water_fill"] = True
            sol["ec_pumps_active_until"] = now + timedelta(seconds=dilution_dose)
            sol["active_pumps"]          = {"water_fill": True}
            sol["last_dose_time"]        = now
            statuses.append(
                f"EC {ec_val:.2f} > {dil_thr} → разбавление ({dilution_dose} с)"
            )
        else:
            errors.append(
                "Уровень воды максимальный — разбавление заблокировано"
            )

    elif ec_val < fert_thr:
        dose_a   = fertilizer_dose
        dose_b   = dose_a * prop_b
        dose_c   = dose_a * prop_c
        max_dose = max(
            dose_a,
            dose_b if prop_b > 0 else 0.0,
            dose_c if prop_c > 0 else 0.0,
        )
        active_pumps = {
            "fertilizer_a": dose_a > 0,
            "fertilizer_b": dose_b > 0,
            "fertilizer_c": dose_c > 0,
        }
        outputs.update(active_pumps)
        sol["ec_pumps_active_until"] = now + timedelta(seconds=max_dose)
        sol["active_pumps"]          = active_pumps
        sol["last_dose_time"]        = now
        statuses.append(
            f"EC {ec_val:.2f} < {fert_thr} → удобрения "
            f"A={dose_a:.1f}с B={dose_b:.1f}с C={dose_c:.1f}с"
        )
    else:
        statuses.append(
            f"EC {ec_val:.2f} в норме [{fert_thr} – {dil_thr}]"
        )

    return {"outputs": outputs, "state": state,
            "errors": errors, "status": statuses}


# ===========================================================================
# МОДУЛЬ 3 — УРОВЕНЬ ВОДЫ
# ===========================================================================

def evaluate_water_level(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление доливом воды.

    Читает/пишет: state["water_level"]
    Управляет:    water_fill (приоритет выше EC)
    """
    cfg = config.get("water_level", {})
    fill_duration   = cfg.get("fill_duration_sec",     15)
    confirmation_td = timedelta(minutes=cfg.get("confirmation_time_min",  3))
    delay_before_td = timedelta(minutes=cfg.get("delay_before_fill_min",  2))
    delay_after_td  = timedelta(minutes=cfg.get("delay_after_fill_min",   5))

    time_str = _safe_get(sensor_data, "time", "00:00:00")
    now = _parse_time_str(time_str)
    if now is None:
        return {
            "outputs": {"water_fill": False},
            "state":   state,
            "errors":  [f"water_level: некорректный формат времени: {time_str!r}"],
            "status":  [],
        }

    water_level = _safe_get(sensor_data, "water_level", "normal")
    wl          = state["water_level"]  # изолированный под-словарь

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

    # Уровень низкий — конечный автомат
    if wl["low_since"] is None:
        wl["low_since"] = now
        wl["phase"]     = "confirming"

    phase = wl["phase"]

    if phase in ("confirming", "idle"):
        elapsed = _safe_elapsed(now, wl["low_since"])
        if elapsed >= confirmation_td.total_seconds():
            wl["phase"]       = "before_fill"
            wl["phase_start"] = now
            statuses.append("Низкий уровень подтверждён — ожидание перед доливом")
        else:
            remaining = int(confirmation_td.total_seconds() - elapsed)
            statuses.append(f"Подтверждение низкого уровня (осталось {remaining} с)")

    elif phase == "before_fill":
        elapsed = _safe_elapsed(now, wl["phase_start"])
        if elapsed >= delay_before_td.total_seconds():
            wl["phase"]      = "filling"
            wl["fill_start"] = now
            outputs["water_fill"] = True
            statuses.append("Долив воды включён")
        else:
            remaining = int(delay_before_td.total_seconds() - elapsed)
            statuses.append(f"Ожидание перед доливом (осталось {remaining} с)")

    elif phase == "filling":
        elapsed = _safe_elapsed(now, wl["fill_start"])
        if elapsed >= fill_duration:
            wl["phase"]       = "after_fill"
            wl["phase_start"] = now
            statuses.append("Долив завершён — пауза после долива")
        else:
            outputs["water_fill"] = True
            remaining = int(fill_duration - elapsed)
            statuses.append(f"Идёт долив воды (осталось {remaining} с)")

    elif phase == "after_fill":
        elapsed = _safe_elapsed(now, wl["phase_start"])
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


# ===========================================================================
# МОДУЛЬ 4 — ТЕМПЕРАТУРА
# ===========================================================================

def _hysteresis_control_temp(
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
    """Гистерезисное управление с таймерами (модуль температуры)."""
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

    # Попытка включить — проверяем паузу
    if new_is_on and not is_on:
        if device_state["off_start"] is not None:
            pause_elapsed = _safe_elapsed(current_time, device_state["off_start"])
            if pause_elapsed < pause_min * 60:
                new_is_on = False
                remaining = int(pause_min * 60 - pause_elapsed)
                error = f"Пауза (осталось {remaining} с)"
            else:
                device_state["work_start"] = current_time
                device_state["off_start"]  = None
        else:
            device_state["work_start"] = current_time

    # Выключение
    if not new_is_on and is_on:
        device_state["off_start"]  = current_time
        device_state["work_start"] = None

    # Таймаут работы
    if new_is_on and device_state["work_start"] is not None:
        worked = _safe_elapsed(current_time, device_state["work_start"])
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

    Читает/пишет: state["temperature"]
    Управляет:    chiller, conditioner, heater
    """
    errors:   List[str] = []
    statuses: List[str] = []

    time_str = _safe_get(sensor_data, "time", "00:00:00")
    now = _parse_time_str(time_str)
    if now is None:
        errors.append(f"temperature: некорректный формат времени: {time_str!r}")
        now = datetime.now()

    temp_air      = _safe_get(sensor_data, "temp_air",      None)
    temp_solution = _safe_get(sensor_data, "temp_solution", None)

    if temp_air is None:
        errors.append("temperature: нет данных temp_air")
    if temp_solution is None:
        errors.append("temperature: нет данных temp_solution")

    if temp_air is None or temp_solution is None:
        return {
            "outputs": {"chiller": False, "conditioner": False, "heater": False},
            "state":   state,
            "errors":  errors,
            "status":  ["Ошибка датчиков температуры — все устройства выключены"],
        }

    t = state["temperature"]

    # Чиллер
    chiller_cfg = config.get("chiller", {})
    chiller_on, t["chiller"], err = _hysteresis_control_temp(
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

    # Кондиционер
    cond_cfg = config.get("conditioner", {})
    cond_on, t["conditioner"], err = _hysteresis_control_temp(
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

    # Обогрев (инвертированная логика)
    heater_cfg = config.get("heater", {})
    heater_on, t["heater"], err = _hysteresis_control_temp(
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
        "outputs": {"chiller": chiller_on,
                    "conditioner": cond_on,
                    "heater": heater_on},
        "state":   state,
        "errors":  errors,
        "status":  statuses,
    }


# ===========================================================================
# МОДУЛЬ 5 — КАЧЕСТВО ВОЗДУХА
# ===========================================================================

def _hysteresis_control_air(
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
    Гистерезисное управление с таймерами (модуль воздуха).
    Принимает device_state напрямую (из state["air"][device_key]).
    """
    dev = device_state

    if dev["is_on"] and dev["last_switched_on"] is None:
        dev["last_switched_on"] = current_time

    work_min = min(min_work_time, max_work_time)
    work_max_v = max(min_work_time, max_work_time)

    def should_turn_on() -> bool:
        return (current_value <= on_threshold
                if invert_logic
                else current_value >= on_threshold)

    def should_turn_off() -> bool:
        return (current_value >= off_threshold
                if invert_logic
                else current_value <= off_threshold)

    if dev["is_on"]:
        worked = _safe_elapsed(current_time, dev["last_switched_on"])

        if worked < timedelta(minutes=work_min).total_seconds():
            return True

        if (dev["planned_work_duration"] is not None
                and worked >= dev["planned_work_duration"].total_seconds()):
            dev["is_on"]                 = False
            dev["last_switched_off"]     = current_time
            dev["planned_work_duration"] = None
            return False

        if should_turn_off():
            dev["is_on"]                 = False
            dev["last_switched_off"]     = current_time
            dev["planned_work_duration"] = None
            return False

        return True

    else:
        if dev["last_switched_off"] is not None:
            paused = _safe_elapsed(current_time, dev["last_switched_off"])
            if paused < timedelta(minutes=min_pause_time).total_seconds():
                return False

        if should_turn_on():
            dev["is_on"]                 = True
            dev["last_switched_on"]      = current_time
            dev["planned_work_duration"] = timedelta(
                minutes=random.randint(work_min, work_max_v)
            )
            return True

        return False


def evaluate_air_quality(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление качеством воздуха.

    Читает/пишет: state["air"]
    Управляет:    dehumidifier, humidifier, exhaust, co2_valve
    """
    errors:   List[str] = []
    statuses: List[str] = []

    time_str = _safe_get(sensor_data, "time", "00:00:00")
    now = _parse_time_str(time_str)
    if now is None:
        errors.append(f"air_quality: некорректный формат времени: {time_str!r}")
        now = datetime.now()

    humidity = _safe_get(sensor_data, "humidity", None)
    temp_air = _safe_get(sensor_data, "temp_air", None)
    co2      = _safe_get(sensor_data, "co2",      None)

    for key, val in [("humidity", humidity),
                     ("temp_air", temp_air),
                     ("co2",      co2)]:
        if val is None:
            errors.append(f"air_quality: нет данных от датчика {key!r}")

    air = state["air"]

    # Осушитель
    dehumidifier_on = False
    if humidity is not None:
        cfg = config.get("dehumidifier", {})
        dehumidifier_on = _hysteresis_control_air(
            humidity,
            cfg.get("on_threshold",  75),
            cfg.get("off_threshold", 65),
            air["dehumidifier"], now,
            cfg.get("work_min", 10),
            cfg.get("work_max", 20),
            cfg.get("pause_min", 10),
        )
    statuses.append(f"Осушитель: {'ВКЛ' if dehumidifier_on else 'ВЫКЛ'}")

    # Увлажнитель (invert)
    humidifier_on = False
    if humidity is not None:
        cfg = config.get("humidifier", {})
        humidifier_on = _hysteresis_control_air(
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
        exhaust_by_temp = _hysteresis_control_air(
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
        exhaust_by_humidity = _hysteresis_control_air(
            humidity,
            cfg.get("on_threshold",  75),
            cfg.get("off_threshold", 65),
            air["exhaust_humidity"], now,
            cfg.get("work_min", 10),
            cfg.get("work_max", 20),
            cfg.get("pause_min",  5),
        )

    exhaust_on = exhaust_by_temp or exhaust_by_humidity
    statuses.append(
        f"Вытяжка: {'ВКЛ' if exhaust_on else 'ВЫКЛ'} "
        f"(по T: {exhaust_by_temp}, по H: {exhaust_by_humidity})"
    )

    # CO2 (invert)
    co2_on = False
    if co2 is not None:
        cfg = config.get("co2", {})
        co2_on = _hysteresis_control_air(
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


# ===========================================================================
# МОДУЛЬ 6 — ТАЙМЕРЫ
# ===========================================================================

def evaluate_timers(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Управление по расписанию: свет, полив, таймеры 1–6.

    Читает:     sensor_data["time"]
    Не пишет в state (таймеры stateless).
    Управляет:  light, watering, timer_1..timer_6
    """
    errors:   List[str] = []
    statuses: List[str] = []
    outputs:  Dict[str, bool] = {}

    device_keys = ["light", "watering"] + [f"timer_{i}" for i in range(1, 7)]

    time_str = _safe_get(sensor_data, "time", "00:00:00")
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

        errors.append(f"{key}: неизвестный режим {mode!r} — выключено")
        outputs[key] = False

    return {
        "outputs": outputs,
        "state":   state,
        "errors":  errors,
        "status":  statuses,
    }


# ===========================================================================
# EVENT LOOP
# ===========================================================================

def run_cycle(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Tuple[Dict[str, bool], Dict[str, Any], List[str], List[str]]:
    """
    Единый цикл обработки.

    Аргументы:
        sensor_data — показания датчиков за текущий момент
        config      — конфиг (get_tomato_config или get_default_config)
        state       — состояние системы (ОБЯЗАТЕЛЬНО передавать между вызовами)

    Возвращает:
        (outputs, state, all_errors, all_statuses)

    Гарантии:
        - Каждый модуль работает изолированно через state["section"]
        - При падении одного модуля остальные продолжают работу
        - water_fill: приоритет WaterLevel > EC
        - Критические лимиты проверяются первыми
    """
    all_errors:   List[str] = []
    all_statuses: List[str] = []

    # 1. Критические лимиты — первыми
    critical = check_critical_limits(sensor_data, config)
    all_errors.extend(critical)

    # 2. Базовые выходы — всё выключено
    final_outputs: Dict[str, bool] = {
        "ph_up":        False,
        "ph_down":      False,
        "fertilizer_a": False,
        "fertilizer_b": False,
        "fertilizer_c": False,
        "water_fill":   False,
        "chiller":      False,
        "conditioner":  False,
        "dehumidifier": False,
        "exhaust":      False,
        "humidifier":   False,
        "co2_valve":    False,
        "heater":       False,
        "light":        False,
        "watering":     False,
        "timer_1":      False,
        "timer_2":      False,
        "timer_3":      False,
        "timer_4":      False,
        "timer_5":      False,
        "timer_6":      False,
    }

    # 3. Вызов модулей
    evaluators = [
        ("pH",          evaluate_ph),
        ("EC",          evaluate_ec),
        ("WaterLevel",  evaluate_water_level),
        ("Temperature", evaluate_temperature),
        ("AirQuality",  evaluate_air_quality),
        ("Timers",      evaluate_timers),
    ]

    module_results: Dict[str, Dict[str, bool]] = {}

    for name, fn in evaluators:
        try:
            result = fn(sensor_data, config, state)
            module_results[name] = result.get("outputs", {})
            all_errors.extend(
                [f"[{name}] {e}" for e in result.get("errors", [])]
            )
            all_statuses.extend(
                [f"[{name}] {s}" for s in result.get("status", [])]
            )
        except Exception as exc:
            all_errors.append(
                f"[{name}] Необработанное исключение: {type(exc).__name__}: {exc}"
            )

    # 4. Слияние выходов
    for name, mod_outputs in module_results.items():
        # water_fill обрабатываем отдельно — пропускаем здесь
        for key, val in mod_outputs.items():
            if key != "water_fill":
                final_outputs[key] = val

    # 5. Приоритет water_fill: WaterLevel > EC
    wl_wants_fill = module_results.get("WaterLevel", {}).get("water_fill", False)
    ec_wants_fill = module_results.get("EC",         {}).get("water_fill", False)
    final_outputs["water_fill"] = wl_wants_fill or ec_wants_fill

    return final_outputs, state, all_errors, all_statuses
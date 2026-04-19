"""
Агрономические профили томата и функции получения конфига.
Параметры основаны на требованиях Solanum lycopersicum
при гидропонном выращивании.
"""

from typing import Any, Dict

from .limits import TOMATO_CRITICAL_LIMITS


# ===========================================================================
# ПРОФИЛИ ПО СТАДИЯМ РОСТА
# ===========================================================================

TOMATO_GROWTH_PROFILES: Dict[str, Dict[str, Any]] = {

    # Стадия 1: Рассада (0–21 день)
    # Слабая корневая система → низкая EC, мягкий температурный режим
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

    # Стадия 2: Вегетация (21–60 день)
    # Активный рост, наращивание биомассы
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

    # Стадия 3: Цветение (60–90 день)
    # Критический период — влажность и температура влияют на опыление
    # Выше 26°C — стерильная пыльца!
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

    # Стадия 4: Плодоношение (90+ день)
    # Максимальное питание, высокая EC для концентрации вкуса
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


# ===========================================================================
# ПОСТРОЕНИЕ КОНФИГА
# ===========================================================================

def get_tomato_config(growth_stage: str = "vegetative") -> Dict[str, Any]:
    """
    Возвращает полный конфиг системы под конкретную стадию роста томата.

    Аргументы:
        growth_stage: "seedling" | "vegetative" | "flowering" | "fruiting"

    Пример:
        config = get_tomato_config("flowering")
        outputs, state, errors, statuses = run_cycle(sensor_data, config, state)

    Raises:
        ValueError: если передана неизвестная стадия
    """
    if growth_stage not in TOMATO_GROWTH_PROFILES:
        raise ValueError(
            f"Неизвестная стадия роста: {growth_stage!r}. "
            f"Доступные: {list(TOMATO_GROWTH_PROFILES.keys())}"
        )

    p = TOMATO_GROWTH_PROFILES[growth_stage]

    return {
        # --------------------------------------------------------------------
        # Модуль pH
        # --------------------------------------------------------------------
        "ph_target":                   p["ph_target"],
        "ph_up_threshold":             p["ph_up_threshold"],
        "ph_down_threshold":           p["ph_down_threshold"],
        "ph_protection_max_deviation": 0.8,
        # Единое время перемешивания в секундах — используют оба модуля pH и EC
        "mixing_time_sec":             600,

        # --------------------------------------------------------------------
        # Модуль EC
        # --------------------------------------------------------------------
        "ec": {
            "ec_fertilizer_threshold":     p["ec_fertilizer_threshold"],
            "ec_dilution_threshold":       p["ec_dilution_threshold"],
            "ec_fertilizer_dose_sec":      2.0,
            "ec_dilution_dose_sec":        2.0,
            "proportion_b_to_a":           1.0,  # A:B = 1:1
            "proportion_c_to_a":           0.5,  # C = половина от A
            "ec_protection_deviation_pct": 25.0,
        },

        # --------------------------------------------------------------------
        # Модуль уровня воды
        # --------------------------------------------------------------------
        "water_level": {
            "fill_duration_sec":     15,
            "confirmation_time_min":  3,
            "delay_before_fill_min":  2,
            "delay_after_fill_min":   5,
        },

        # --------------------------------------------------------------------
        # Модуль температуры
        # --------------------------------------------------------------------
        "chiller": {
            # Раствор томатов: оптимум 18–22°C
            # Включаем при 23°C, охлаждаем до 20°C
            "on_threshold":  23.0,
            "off_threshold": 20.0,
            "work_max":      20.0,
            "pause_min":     10.0,
        },
        "conditioner": {
            # Воздух томатов днём: 22–26°C
            # Включаем при 27°C, выключаем при 25°C
            "on_threshold":  27.0,
            "off_threshold": 25.0,
            "work_max":      20.0,
            "pause_min":     10.0,
        },
        "heater": {
            # Не даём упасть ниже 18°C (ночной минимум)
            # inverted=True: включаем при temp <= 18, выключаем при >= 20
            "on_threshold":  18.0,
            "off_threshold": 20.0,
            "work_max":      30.0,
            "pause_min":     10.0,
        },

        # --------------------------------------------------------------------
        # Модуль воздуха
        # --------------------------------------------------------------------
        "dehumidifier": {
            # Выше 75% — риск Botrytis cinerea (серая гниль)
            "on_threshold":  75,
            "off_threshold": 65,
            "work_min":      10,
            "work_max":      20,
            "pause_min":     10,
        },
        "humidifier": {
            # Ниже 50% — закрытие устьиц, стресс
            # invert_logic=True: вкл при humidity <= 50, выкл при >= 60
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
            # Томаты: оптимум 1000–1200 ppm
            # invert_logic=True: вкл при co2 <= 900, выкл при >= 1200
            "on_threshold":   900,
            "off_threshold": 1200,
            "work_min":        5,
            "work_max":       15,
            "pause_min":      10,
        },

        # --------------------------------------------------------------------
        # Модуль таймеров
        # --------------------------------------------------------------------
        "timers": {
            "light": {
                "mode":         "schedule",
                "schedule_on":  p["light_on"],
                "schedule_off": p["light_off"],
            },
            "watering": {
                "mode":         "schedule",
                "schedule_on":  "07:00:00",
                "schedule_off": "21:00:00",
            },
            "timer_1": {"mode": "off"},
            "timer_2": {"mode": "off"},
            "timer_3": {"mode": "off"},
            "timer_4": {"mode": "off"},
            "timer_5": {"mode": "off"},
            "timer_6": {"mode": "off"},
        },

        # --------------------------------------------------------------------
        # Критические лимиты и метаданные
        # --------------------------------------------------------------------
        "critical_limits":      TOMATO_CRITICAL_LIMITS,
        "_growth_stage":        growth_stage,
        "_profile_description": p["description"],
    }


def get_default_config() -> Dict[str, Any]:
    """
    Конфиг по умолчанию — вегетативная стадия томата.
    Используйте get_tomato_config(stage) для явного выбора стадии.
    """
    return get_tomato_config("vegetative")
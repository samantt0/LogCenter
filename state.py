"""
Начальное состояние системы.
Каждый модуль имеет изолированный под-словарь — нет риска конфликта ключей.
"""

from typing import Any, Dict


def get_initial_state() -> Dict[str, Any]:
    """
    Возвращает полностью инициализированное начальное состояние.

    Структура:
        state["solution"]    — общий раствор (pH + EC)
        state["water_level"] — конечный автомат долива воды
        state["temperature"] — состояние чиллера, кондиционера, обогрева
        state["air"]         — состояние осушителя, увлажнителя, вытяжки, CO2

    Важно:
        state передаётся между вызовами run_cycle и накапливает историю.
        Не пересоздавайте state на каждом цикле — потеряете таймеры.
    """
    return {
        # Общий раствор — читают и пишут оба модуля: pH и EC
        "solution": {
            "last_dose_time":        None,  # datetime последнего дозирования
            "ec_pumps_active_until": None,  # datetime до которого насосы активны
            "active_pumps":          {},    # {"fertilizer_a": True, ...}
        },

        # Уровень воды — конечный автомат
        "water_level": {
            "phase":       "idle",  # idle|confirming|before_fill|filling|after_fill
            "low_since":   None,    # datetime фиксации низкого уровня
            "phase_start": None,    # datetime начала текущей фазы
            "fill_start":  None,    # datetime начала долива
        },

        # Температура — гистерезис + таймеры для каждого устройства
        "temperature": {
            "chiller": {
                "is_on":      False,
                "work_start": None,  # datetime включения
                "off_start":  None,  # datetime выключения (для паузы)
            },
            "conditioner": {
                "is_on":      False,
                "work_start": None,
                "off_start":  None,
            },
            "heater": {
                "is_on":      False,
                "work_start": None,
                "off_start":  None,
            },
        },

        # Воздух — гистерезис + таймеры для каждого устройства
        "air": {
            "dehumidifier": {
                "is_on":                 False,
                "last_switched_on":      None,
                "last_switched_off":     None,
                "planned_work_duration": None,  # timedelta
            },
            "humidifier": {
                "is_on":                 False,
                "last_switched_on":      None,
                "last_switched_off":     None,
                "planned_work_duration": None,
            },
            "exhaust_temp": {
                "is_on":                 False,
                "last_switched_on":      None,
                "last_switched_off":     None,
                "planned_work_duration": None,
            },
            "exhaust_humidity": {
                "is_on":                 False,
                "last_switched_on":      None,
                "last_switched_off":     None,
                "planned_work_duration": None,
            },
            "co2_valve": {
                "is_on":                 False,
                "last_switched_on":      None,
                "last_switched_off":     None,
                "planned_work_duration": None,
            },
        },
    }
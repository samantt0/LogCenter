"""
Главный контроллер — event loop.
Вызывает все модули, собирает выходы, разрешает приоритеты.
"""

from typing import Any, Dict, List, Tuple

from .limits import check_critical_limits
from .modules import (
    evaluate_ph,
    evaluate_ec,
    evaluate_water_level,
    evaluate_temperature,
    evaluate_air_quality,
    evaluate_timers,
)


# Полный список выходов системы с безопасным значением по умолчанию
_DEFAULT_OUTPUTS: Dict[str, bool] = {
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


def run_cycle(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Tuple[Dict[str, bool], Dict[str, Any], List[str], List[str]]:
    """
    Единый цикл обработки: вызывает все модули и собирает результат.

    Аргументы:
        sensor_data — показания датчиков за текущий момент
        config      — конфиг (get_tomato_config или get_default_config)
        state       — состояние системы (ПЕРЕДАВАТЬ МЕЖДУ ВЫЗОВАМИ)

    Возвращает:
        outputs      — словарь выходов {имя_устройства: bool}
        state        — обновлённое состояние
        all_errors   — список всех ошибок цикла
        all_statuses — список всех статусных сообщений

    Порядок приоритетов:
        1. Критические лимиты проверяются первыми
        2. water_fill: WaterLevel > EC (долив по уровню важнее разбавления)
        3. При падении одного модуля остальные продолжают работу

    Пример:
        config = get_tomato_config("vegetative")
        state  = get_initial_state()

        while True:
            sensor_data = backend.get_sensor_data()
            outputs, state, errors, statuses = run_cycle(sensor_data, config, state)
            backend.send_outputs(outputs)
            time.sleep(10)
    """
    all_errors:   List[str] = []
    all_statuses: List[str] = []

    # 1. Критические лимиты — проверяем первыми, до любой логики управления
    critical = check_critical_limits(sensor_data, config)
    all_errors.extend(critical)

    # 2. Базовые выходы — всё выключено (безопасное состояние по умолчанию)
    final_outputs: Dict[str, bool] = _DEFAULT_OUTPUTS.copy()

    # 3. Последовательный вызов модулей
    #    Порядок важен: pH и EC должны идти до остальных,
    #    чтобы state["solution"]["last_dose_time"] был актуален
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
                f"[{name}] Необработанное исключение: "
                f"{type(exc).__name__}: {exc}"
            )

    # 4. Слияние выходов (water_fill — отдельно, см. шаг 5)
    for name, mod_outputs in module_results.items():
        for key, val in mod_outputs.items():
            if key != "water_fill":
                final_outputs[key] = val

    # 5. Приоритет water_fill: WaterLevel > EC
    #    Долив по уровню важнее разбавления по EC.
    #    Оба модуля могут захотеть включить water_fill одновременно —
    #    результат тот же (True), но логика явная и прозрачная.
    wl_wants_fill = module_results.get("WaterLevel", {}).get("water_fill", False)
    ec_wants_fill = module_results.get("EC",         {}).get("water_fill", False)
    final_outputs["water_fill"] = wl_wants_fill or ec_wants_fill

    return final_outputs, state, all_errors, all_statuses
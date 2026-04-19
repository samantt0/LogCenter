"""
Критические лимиты параметров для томата и функция их проверки.
Solanum lycopersicum — гидропоника, искусственное освещение.
"""

from typing import Any, Dict, List

from .utils import safe_get


# Выход за эти границы означает аварию вне зависимости от стадии роста
TOMATO_CRITICAL_LIMITS: Dict[str, float] = {
    "ph_min":            5.5,   # ниже — блокировка усвоения Ca, Mg, P
    "ph_max":            7.0,   # выше — блокировка усвоения Fe, Mn, Zn
    "ec_min":            1.5,   # ниже — голодание растений
    "ec_max":            5.0,   # выше — осмотический стресс, ожог корней
    "temp_solution_min": 14.0,  # ниже — корни не усваивают воду и питание
    "temp_solution_max": 26.0,  # выше — дефицит O2 в растворе, патогены
    "temp_air_min":      14.0,  # ниже — остановка роста, повреждение пыльцы
    "temp_air_max":      32.0,  # выше — опадание цветов, тепловой стресс
    "humidity_min":      40.0,  # ниже — закрытие устьиц, стресс
    "humidity_max":      90.0,  # выше — массовое поражение Botrytis
    "co2_min":           400,   # ниже — фотосинтез подавлен
    "co2_max":           2000,  # выше — токсично для растений
}


def check_critical_limits(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
) -> List[str]:
    """
    Проверяет критические границы параметров среды.
    Возвращает список критических ошибок (пустой список = всё в норме).

    Вызывается первой в run_cycle — до любой управляющей логики.
    При наличии ошибок бэкенд должен уведомить оператора.
    Система продолжает работу даже при критических ошибках.

    Аргументы:
        sensor_data — текущие показания датчиков
        config      — конфиг (берём limits из config["critical_limits"])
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
        val = safe_get(sensor_data, key, None)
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
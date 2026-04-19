"""
Модуль управления EC (электропроводностью) раствора.
Управляет дозаторами удобрений A/B/C и доливом воды для разбавления.
"""

from datetime import timedelta
from typing import Any, Dict, List

from ..utils import parse_time_str, safe_get, safe_elapsed


def evaluate_ec(
    sensor_data: Dict[str, Any],
    config: Dict[str, Any],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Анализирует EC и управляет дозированием удобрений или разбавлением.

    Логика:
        1. Если идёт перемешивание — ждём (общий таймер с pH)
        2. Если насосы ещё работают  — держим их включёнными
        3. Если EC > ec_dilution_threshold  → разбавляем водой
        4. Если EC < ec_fertilizer_threshold → дозируем удобрения A/B/C

    Входные данные из sensor_data:
        "ec"          (float) — текущая EC (мСм/см)
        "water_level" (str)   — "low" | "normal" | "high"
        "time"        (str)   — "HH:MM:SS"

    Читает/пишет:
        state["solution"] — общий с pH (last_dose_time + состояние насосов)

    Управляет выходами:
        fertilizer_a, fertilizer_b, fertilizer_c (bool)
        water_fill (bool) — только для разбавления, приоритет ниже WaterLevel
    """
    outputs: Dict[str, bool] = {
        "fertilizer_a": False,
        "fertilizer_b": False,
        "fertilizer_c": False,
        "water_fill":   False,
    }
    errors:   List[str] = []
    statuses: List[str] = []

    time_str = safe_get(sensor_data, "time", "00:00:00")
    now = parse_time_str(time_str)
    if now is None:
        errors.append(f"EC: некорректный формат времени: {time_str!r}")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    ec_val = safe_get(sensor_data, "ec", None)
    if ec_val is None:
        errors.append("EC: нет данных от датчика EC")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    water_level = safe_get(sensor_data, "water_level", "normal")
    conf        = config.get("ec", {})
    sol         = state["solution"]

    dil_thr  = conf.get("ec_dilution_threshold",   3.0)
    fert_thr = conf.get("ec_fertilizer_threshold", 2.0)

    # Защита EC — предупреждение о значительном отклонении
    target_ec = (dil_thr + fert_thr) / 2
    if target_ec > 0:
        deviation = abs(ec_val - target_ec) / target_ec * 100
        prot = conf.get("ec_protection_deviation_pct", 25.0)
        if prot > 0 and deviation > prot:
            errors.append(
                f"EC Protection: отклонение {deviation:.1f}% "
                f"> допустимых {prot}%"
            )

    # Блокировка перемешивания (общий таймер с pH через last_dose_time)
    mixing_time_sec = config.get("mixing_time_sec", 600)
    elapsed = safe_elapsed(now, sol["last_dose_time"])

    if elapsed < mixing_time_sec:
        remaining = int(mixing_time_sec - elapsed)
        statuses.append(
            f"Перемешивание (осталось {remaining} с) — EC заблокирован"
        )
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Насосы ещё работают (активное дозирование)
    if (sol["ec_pumps_active_until"] is not None
            and now < sol["ec_pumps_active_until"]):
        outputs.update(sol["active_pumps"])
        statuses.append("Дозирование реагентов (активно)")
        return {"outputs": outputs, "state": state,
                "errors": errors, "status": statuses}

    # Решение по EC
    dilution_dose   = conf.get("ec_dilution_dose_sec",    2.0)
    fertilizer_dose = conf.get("ec_fertilizer_dose_sec",  2.0)
    prop_b          = conf.get("proportion_b_to_a",        1.0)
    prop_c          = conf.get("proportion_c_to_a",        0.5)

    if ec_val > dil_thr:
        # Разбавление — только если уровень воды не максимальный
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
        # Дозирование удобрений с учётом пропорций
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
            f"A={dose_a:.1f}с  B={dose_b:.1f}с  C={dose_c:.1f}с"
        )
    else:
        statuses.append(
            f"EC {ec_val:.2f} в норме [{fert_thr} – {dil_thr}]"
        )

    return {"outputs": outputs, "state": state,
            "errors": errors, "status": statuses}
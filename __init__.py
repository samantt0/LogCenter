"""
Greenhouse Controller
Библиотека управления умной теплицей для выращивания томатов.

Быстрый старт:
    from greenhouse import run_cycle, get_tomato_config, get_initial_state
"""

from .controller import run_cycle
from .config import get_tomato_config, get_default_config, TOMATO_GROWTH_PROFILES
from .state import get_initial_state
from .limits import TOMATO_CRITICAL_LIMITS, check_critical_limits

__all__ = [
    "run_cycle",
    "get_tomato_config",
    "get_default_config",
    "get_initial_state",
    "check_critical_limits",
    "TOMATO_CRITICAL_LIMITS",
    "TOMATO_GROWTH_PROFILES",
]
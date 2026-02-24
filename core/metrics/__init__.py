from __future__ import annotations

"""
Пакет метрик.

Экспортируем analyze_posts, чтобы работал импорт:
    from core.metrics import analyze_posts

Фактическая реализация функции лежит в core/metrics/scoring.py.
"""

from .scoring import analyze_posts

__all__ = ["analyze_posts"]

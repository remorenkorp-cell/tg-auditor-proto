from __future__ import annotations

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import Callable

# Явно подгружаем реализацию из core/anonymize.py,
# чтобы избежать конфликта с пакетом core/anonymize/.
_module_path = Path(__file__).resolve().parent.parent / "anonymize.py"
_spec = spec_from_file_location("core._anonymize_mod", _module_path)
if _spec is None or _spec.loader is None:
    raise ImportError("Failed to load anonymize module")
_module = module_from_spec(_spec)
_spec.loader.exec_module(_module)

scrub: Callable = getattr(_module, "scrub")
scrub_posts: Callable = getattr(_module, "scrub_posts")

__all__ = ["scrub", "scrub_posts"]

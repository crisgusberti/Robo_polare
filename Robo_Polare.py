# -*- coding: utf-8 -*-
"""Ponto de entrada raiz do Robô Polare.

Permite executar diretamente pela raiz do repositório ou empacotar via PyInstaller.
"""

from __future__ import annotations

import sys
from pathlib import Path


def _ensure_src_on_path() -> None:
    src_dir = Path(__file__).resolve().parent / "src"
    src_str = str(src_dir)
    if src_dir.is_dir() and src_str not in sys.path:
        sys.path.insert(0, src_str)


_ensure_src_on_path()

from robo_polare.main import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())

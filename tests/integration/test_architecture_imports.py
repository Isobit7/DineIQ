"""Architecture boundary checks ensuring clean separation between backend and UI."""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _imported_top_packages(py_file: Path) -> set[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"))
    pkgs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            pkgs.add(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                pkgs.add(alias.name.split(".")[0])
    return pkgs


def test_backend_does_not_import_ui_or_streamlit() -> None:
    forbidden = {"ui", "streamlit", "components", "views"}
    offenders: list[str] = []
    for py_file in sorted((ROOT / "src").rglob("*.py")):
        hits = sorted(_imported_top_packages(py_file) & forbidden)
        if hits:
            offenders.append(f"{py_file.relative_to(ROOT)} imports {hits}")
    assert not offenders, "Backend layer must stay UI/Streamlit-free:\n" + "\n".join(offenders)


def test_config_layer_does_not_import_ui_or_src() -> None:
    forbidden = {"ui", "src", "streamlit"}
    offenders: list[str] = []
    for py_file in sorted((ROOT / "config").rglob("*.py")):
        hits = sorted(_imported_top_packages(py_file) & forbidden)
        if hits:
            offenders.append(f"{py_file.relative_to(ROOT)} imports {hits}")
    assert not offenders, "Config layer must stay independent:\n" + "\n".join(offenders)


def test_no_legacy_root_ui_folders() -> None:
    assert not (ROOT / "components").exists()
    assert not (ROOT / "views").exists()

from __future__ import annotations

from pathlib import Path


def test_python_project_files_are_configured(root_dir):
    assert (root_dir / "pyproject.toml").exists()
    assert (root_dir / "scripts" / "ingest_sources.py").exists()
    assert (root_dir / "scripts" / "index_documents.py").exists()
    assert Path(root_dir / "backend" / "api" / "app.py").exists()


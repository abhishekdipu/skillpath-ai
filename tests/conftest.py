import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def pipeline_root(tmp_path_factory):
    """Run the whole pipeline once against an isolated copy of the repo data/config."""
    root = tmp_path_factory.mktemp("skillpath")
    shutil.copytree(REPO / "data" / "synthetic", root / "data" / "synthetic")
    shutil.copytree(REPO / "config", root / "config")
    os.environ["SKILLPATH_ROOT"] = str(root)
    import importlib

    import skillpath.config as cfg
    importlib.reload(cfg)
    # re-bind modules that imported config paths at import time
    import skillpath.common.taxonomy as tax
    tax.taxonomy.cache_clear()
    from skillpath.orchestration.pipeline import run
    manifest = run(fresh=True, with_events=True)
    assert manifest["status"] == "SUCCESS", manifest
    return root, manifest

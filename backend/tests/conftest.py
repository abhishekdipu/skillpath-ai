import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def pipeline_root(tmp_path_factory):
    """Run the whole pipeline once against an isolated copy of the repo's source data and config.

    Settings resolve paths from SKILLPATH_ROOT on every call, so no module reloading is needed.
    """
    root = tmp_path_factory.mktemp("skillpath")
    shutil.copytree(REPO / "data" / "synthetic", root / "data" / "synthetic")
    shutil.copytree(REPO / "config", root / "config")
    os.environ["SKILLPATH_ROOT"] = str(root)
    from skillpath.orchestration.pipeline import run
    manifest = run(fresh=True, with_events=True)
    assert manifest["status"] == "SUCCESS", manifest
    return root, manifest

import os
import shutil
from pathlib import Path

import pytest

from tape_qc import fixtures

HAVE_FFMPEG = bool(shutil.which("ffmpeg") or Path("/usr/local/bin/ffmpeg").exists())


@pytest.fixture(scope="session")
def clips(tmp_path_factory):
    """All defect clips, generated once per run (never committed)."""
    if not HAVE_FFMPEG:
        pytest.skip("ffmpeg not installed")
    d = Path(os.environ.get("TAPE_QC_FIXTURES") or tmp_path_factory.mktemp("clips"))
    return fixtures.make_all(d)

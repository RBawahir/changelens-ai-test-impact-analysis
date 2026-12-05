import os
import sys
import tempfile
from pathlib import Path

_tmp = Path(tempfile.mkdtemp(prefix="cl_tests_"))
os.environ["CHANGELENS_RUNS_DIR"] = str(_tmp / "runs")
os.environ["CHANGELENS_DATA_DIR"] = str(_tmp / "data")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402

APP = Path(__file__).resolve().parents[1]


def find_sample():
    for name in ("BookTrackerApp", "books-tracker"):
        b = APP.parent / name
        if (b / "docs" / "Books_Tracker_PRD_v1.0.md").exists() and (b / "change_request" / "CR-001.md").exists():
            return b
    return None


@pytest.fixture()
def sample():
    b = find_sample()
    if b is None:
        pytest.skip("Books Tracker sample (with CR-001) not found next to ChangeLensApp")
    return b


@pytest.fixture()
def sample_inputs(sample):
    return {"prd": [str(sample / "docs" / "Books_Tracker_PRD_v1.0.md")],
            "api_spec": [str(sample / "api" / "openapi.yaml")],
            "tcd": [str(sample / "docs" / "Test_Case_Document_v1.0.xlsx")],
            "test_code": str(sample / "tests"), "cr": [str(sample / "change_request" / "CR-001.md")], "cr_text": ""}

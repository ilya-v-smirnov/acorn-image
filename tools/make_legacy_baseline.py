"""Record the numbers produced by the original 2019 implementation.

The result, ``tests/data/legacy_baseline.json``, pins the rewritten analysis
core to the behaviour of the original program. It can only be regenerated from
a revision that still contains the original ``acorn`` package.
"""

import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
warnings.simplefilter("ignore")

from samples import CELLS, SAMPLES, WOUND_REPORT_SETTINGS, restored_cells  # noqa: E402

from acorn.image_analysis import CellConfluent, CellCounter, WoundImage  # noqa: E402

COMMON = {
    "channel": "BW",
    "contr": 1.2,
    "blur_radius": 1,
    "equal_exposure": True,
    "filt": "Mean",
    "mode": "Borders",
    "offset": 0,
}


def main() -> None:
    """Write the baseline, using the folder given as argument for scratch files."""
    baseline: dict[str, dict[str, object]] = {
        "wound": {},
        "confluence": {},
        "cells": {},
    }
    for path in sorted((SAMPLES / "Wounds").glob("*.JPG")):
        wound = WoundImage(str(path))
        wound(**COMMON, **WOUND_REPORT_SETTINGS)
        area, width = wound.get_stat()
        baseline["wound"][path.name] = {
            "area_pct": float(area),
            "width_px": float(width),
        }
    for path in sorted((SAMPLES / "Confluent").glob("*.JPG")):
        confluent = CellConfluent(str(path))
        confluent(**COMMON, disk_radius=3, min_wound=0.1, min_objects=0.05)
        baseline["confluence"][path.name] = {
            "confluence_pct": float(confluent.get_stat())
        }
    scratch = Path(sys.argv[1])
    for name, case in CELLS.items():
        path = scratch / f"{name}.png"
        restored_cells(name).save(path)
        counter = CellCounter(str(path))
        counter(**case["legacy_settings"])
        objects, debris, cells = counter.get_stat()
        mean, sd, confl = counter.get_additional_stat()
        baseline["cells"][name] = {
            "objects": int(objects),
            "debris": int(debris),
            "cells": int(cells),
            "mean_cell_area_px": float(mean),
            "sd_cell_area_px": float(sd),
            "covered_area_pct": float(confl),
        }
    target = ROOT / "tests" / "data" / "legacy_baseline.json"
    target.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

# User guide

- [Analysing images](#analysing-images)
- [Wound healing](#wound-healing)
- [Confluence](#confluence)
- [Cell counter](#cell-counter)
- [Report](#report)
- [Using the analyses from Python](#using-the-analyses-from-python)

To install and start the program, see the [README](../README.md).

## Analysing images

![The main window](images/window_wound.jpg)

1. Choose the assay at the top: **Wound healing**, **Confluence** or **Cell counter**.
2. Click **Open folder…** and choose the folder with your images. Tick **Include
   subfolders** to see those as well.
3. Click **Analyse image** and check the outline.
4. If the outline is wrong, change the settings on the right and analyse again. Hold the
   mouse pointer over a setting to see what it does.
5. Click **Analyse all**. Every image is analysed with the same settings and added to
   the report. **Stop** ends the analysis early and keeps the results so far.
6. Go through the images and check each outline. Images with a green tick have been
   analysed, and selecting one shows its outline again, using the current settings. A
   red cross marks an image that failed, and a warning sign a doubtful result. Hold the
   mouse pointer over the image to see why.
7. Click **Export CSV…** to save the report.

JPEG, PNG, TIFF and BMP images can be opened. Files with several frames, such as
Z-stacks or time series, must first be split into separate images.

### Looking at an image

- Turn the mouse wheel to zoom and drag to move. Double-click to see the whole image.
- **Show** switches between the original image, the corrected image, and the detected
  cells in white. In the cell counter, debris is gray.
- **Outline** shows or hides the outline. Its width and colour also apply to saved images.
- **Threshold profile** plots the texture or brightness along the yellow line, which you
  can drag. The dashed line is the threshold. It helps to find the right offset: cells
  should rise above it and free space should stay below. In `Contrast` mode it is the
  other way round.

### Keyboard shortcuts

| Keys | Action |
| --- | --- |
| Ctrl+O | Open a folder |
| F5 | Analyse the image |
| Ctrl+F5 | Analyse all images |
| Ctrl+S | Export the report |
| Ctrl+1, Ctrl+2, Ctrl+3 | Switch between the assays |

## Wound healing

Measures the cell-free area and its mean width.

| Problem | What to try |
| --- | --- |
| The outline includes gaps between cells | Increase **Min. free area** |
| Cells or debris inside the wound are outlined | Increase **Min. cell area** |
| The wound is nearly closed and not found | Reduce **Min. free area** |
| The outline lies inside the cell layer | Lower the **Threshold offset** in steps of 0.5 % |
| Dirt or noise in the wound is taken for cells | Raise the **Threshold offset**, or increase the **Blur radius** |
| The edge is too rough | Increase the **Smoothing radius**. If it is too large, parts of the wound are lost |
| Cells are stained and darker than the background | Set **Cells differ by** to `Contrast` and **Threshold** to `Otsu` |

Set **Wound runs** to the direction of the wound, or the mean width will be wrong. Set
**Pixel size** to get the results in micrometres as well. The pixel size depends on the
objective and the camera, and is often stored with the original image.

## Confluence

![The confluence assay](images/window_confluence.jpg)

Measures the share of the image covered by cells. The settings are the same as for
wounds, with different default values.

**Check every outline.** This assay reacts strongly to small changes of the settings. If
the lighting is uneven and cells in dark areas are missed, turn on **Even out local
contrast**. Leave it off if there are few cells, or empty areas may be taken for cells.

**Images with hardly any cells** can give results close to 100 %. A warning sign in the
list of images marks results that may be far too high. The same results have `True` in the
column `needs_check` of the report. Check their outlines. If they include empty areas,
raise the **Threshold offset** to 1 %, and use it for all images you compare. See
[how reliable it is](algorithms.md#how-reliable-is-it).

## Cell counter

![The cell counter](images/window_cells.jpg)

Counts cells that are brighter than the background. For dark cells, as in the picture,
tick **Invert**. For fluorescence images, choose the **Channel** of the dye.

| Problem | What to try |
| --- | --- |
| "The Minimum threshold needs…" | Set the first **Threshold** to `Otsu` |
| A round cell is split into several | Increase the **Separation radius**, then **Min. distance** |
| A long cell is split into several | Increase **Min. distance** |
| Touching cells are counted as one | Reduce the **Separation radius**, or raise the first **Threshold offset** |
| Outlines are too tight, or faint cells are missed | Lower both **Threshold offsets** |
| Debris is counted as cells | Increase **Min. cell area** |
| Cells at the edge are not counted | Reduce **Min. distance** |

*The picture shows a photograph restored from a copy with outlines, because the original
is lost.*

## Report

Each assay has its own report. **Analyse all** adds every result, **Add to report** adds
the current one. The same result is never added twice.

Tick **Save outlined images** to save a PNG copy with the outline of every image that is
added. Existing files are never overwritten.

When exporting, choose the file type that matches your spreadsheet program:

- **CSV with decimal point** for most programs, and Excel in English.
- **CSV for Excel with decimal comma** for Excel in Russian, German, French and other
  languages that write decimals with a comma.

The first columns contain the results:

| Column | Meaning |
| --- | --- |
| `file` | The image |
| `wound_area_pct`, `wound_area_um2` | Wound area in percent of the image and in µm² |
| `wound_width_px`, `wound_width_um` | Mean width of the wound |
| `confluence_pct` | Share of the image covered by cells |
| `needs_check` | `True` if the confluence may be far too high |
| `cell_count`, `debris_count` | Numbers of cells and of smaller objects |
| `mean_cell_area_px`, `sd_cell_area_px` | Mean and standard deviation of the cell area |
| `mean_cell_area_um2`, `sd_cell_area_um2` | The same in µm² |
| `covered_area_pct` | Share of the image covered by the counted cells |

Columns in micrometres appear only if the pixel size is set. The remaining columns
contain all settings used, so that every result can be reproduced.

## Using the analyses from Python

The analyses also work without the window:

```python
from pathlib import Path

from acorn_image.core import (
    Report,
    WoundParams,
    analyze_wound,
    find_images,
    run_batch,
)

params = WoundParams(min_free_area_pct=5, pixel_size_um=0.65)
report = Report()

for item in run_batch(find_images(Path("Sample Images/Wounds")), analyze_wound, params):
    if item.result is None:
        print(item.path.name, "failed:", item.error)
    else:
        print(item.path.name, f"{item.result.area_pct:.1f} %")
        report.add(item.path, params, item.result.measurements())

report.save_csv(Path("wounds.csv"))
```

`analyze_confluence` with `ConfluenceParams` and `count_cells` with `CellCountParams`
work in the same way. The settings are described in the source code of
[`wound.py`](../src/acorn_image/core/wound.py),
[`cells.py`](../src/acorn_image/core/cells.py) and
[`correction.py`](../src/acorn_image/core/correction.py).

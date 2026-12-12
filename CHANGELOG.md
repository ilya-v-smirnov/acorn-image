# Changelog

## 1.0.0 (unreleased)

The interface is new and built with PySide6. The analysis is now a library,
`acorn_image.core`, that works without it. With the same
settings it gives the same results as the original program on the sample images,
except where noted below.

### Added

- One window for all three assays, with images, settings, results and the report
  side by side. Each assay keeps its own settings and report.
- Zooming and moving the image, and an outline that can be hidden or recoloured.
- Analysis in the background, with progress and a way to stop.
- A warning when settings have changed since the result was calculated, and a
  question before an unsaved report is lost.
- Light and dark appearance, following the system.
- PNG, TIFF and BMP images, including 16-bit gray ones.
- Results in micrometres when the pixel size is known.
- Wounds that run horizontally.
- CSV files for Excel with either a decimal point or a decimal comma.
- A warning when the confluence may be far too high because there are hardly any
  cells, also as the column `needs_check` in the report.
- A Windows program that runs without Python can be built from the source code.
- The MIT licence.

### Changed

- The `BW` channel is now called `Gray`. On colour images it is the perceived
  brightness; it used to be the red channel. Gray images are not affected.
- In `Contrast` mode, pixels exactly at the threshold now count as cells. They
  used to count as background, which slightly underestimated the cell area.
- The confluence assay no longer evens out local contrast by default, because empty
  areas between sparse cells were taken for cells. Confluence is lower as a result:
  by 6 to 7 percentage points on three sample images and by 18 on the fourth. Turn
  the setting on to compare with older results.
- Touching cells are separated by one line in the outlined image instead of two.
- Report columns have names that include the unit, such as `wound_area_pct`.
- Outlined images are saved as PNG instead of JPEG.
- Contrast must be above 0. Use inversion instead of negative contrast.

### Fixed

- Outline width and colour can be changed. The old window for them stopped the
  program from working.
- Analysing all images works with subfolders and with a single image.
- Scrolling over the settings no longer changes them by accident.
- A damaged image no longer stops the analysis of the images after it.
- Saving a report no longer changes the report or lets duplicates into it.
- The image slice can be shown at the very bottom of the image.
- An image without cells gives a count of 0 instead of an error.

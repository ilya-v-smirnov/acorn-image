# Changelog

## 1.0.0 (unreleased)

The analysis is now a library, `acorn_image.core`, that works without the
graphical interface. With the same settings it gives the same results as the
original program on the sample images, except where noted below.

### Added

- PNG, TIFF and BMP images, including 16-bit gray ones.
- Results in micrometres when the pixel size is known.
- Wounds that run horizontally.
- CSV files for Excel with either a decimal point or a decimal comma.

### Changed

- The `BW` channel is now called `Gray`. On colour images it is the perceived
  brightness; it used to be the red channel. Gray images are not affected.
- In `Contrast` mode, pixels exactly at the threshold now count as cells. They
  used to count as background, which slightly underestimated the cell area.
- Report columns have names that include the unit, such as `wound_area_pct`.
- Contrast must be above 0. Use inversion instead of negative contrast.

### Fixed

- A damaged image no longer stops the analysis of the images after it.
- Saving a report no longer changes the report or lets duplicates into it.
- The image slice can be shown at the very bottom of the image.
- An image without cells gives a count of 0 instead of an error.

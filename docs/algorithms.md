# How the measurements work

This page explains what the program calculates and where it can go wrong. For
instructions, see the [user guide](user-guide.md).

Every analysis starts with the same image correction and ends with an outline. The
outline shows exactly what was measured, so **check it before trusting a number**.

## Image correction

All analyses work on one 8-bit gray image. The steps are applied in this order:

1. **Channel.** Red, green, blue, or `Gray`, which is the perceived brightness. Gray
   images ignore this setting.
2. **Invert.** Swaps dark and light.
3. **Brightness** and **contrast.** Factors, where 1 changes nothing.
4. **Blur.** A Gaussian blur that removes fine noise.
5. **Even out local contrast.** Adaptive histogram equalisation (CLAHE). It
   compensates for uneven lighting, but also amplifies noise in empty areas.

Gray images with more than 8 bits are first stretched so that the darkest pixel
becomes 0 and the brightest 255. This is done for each image separately. Brightness
therefore cannot be compared between such images, while areas and counts can.

## Thresholds

A threshold separates cells from the background. There are three ways to choose it:

| Threshold | Choice | Suits |
| --- | --- | --- |
| Mean | Mean of all values | Textured, unstained cells |
| Otsu | Best split into two groups [1] | Stained cells |
| Minimum | Valley between two histogram peaks [2] | Cells clearly different from the background |

Minimum gives an error if the histogram does not have two peaks.

**Threshold offset** shifts the threshold by a percentage of the whole value range.
In `Borders` mode, described below, thresholds are small: 0.06 to 0.10 for the sample
wounds, on a scale from 0 to 1. An offset of 0.5 % adds 0.005, which is already a
noticeable change.

## Wound healing and confluence

Both assays divide the image into cells and free space.

![The steps of the wound healing assay](images/steps_wound.jpg)

*From left to right: original, corrected image, texture, texture above the threshold,
and the outline of the wound.*

1. **Signal.** In `Borders` mode the signal is the texture of the image: the strength
   of its edges, found with a Sobel filter. Cells have texture and free space does
   not. In `Contrast` mode the signal is the corrected image itself, and cells must be
   darker than the background.
2. **Threshold.** Pixels with enough texture, or dark enough, are cells.
3. **Smoothing.** Gaps and specks thinner than the smoothing radius disappear
   (morphological closing, then opening).
4. **Debris.** Cell areas below `Min. cell area` become free space.
5. **Gaps.** Free areas below `Min. free area` become part of the cells.

The results are:

- **Wound area:** the share of free space in the image.
- **Mean width:** the free area divided by the length of the image side along which the
  wound runs. This is the true mean width only if the wound crosses the whole image
  roughly parallel to that side. For a tilted wound, the result is larger than the
  width measured across the wound.
- **Confluence:** 100 % minus the share of free space.

### How reliable is it?

**Wounds.** On the seven sample images, a threshold offset of ±0.5 % changes the wound
area by at most 0.5 percentage points. The smoothing radius matters more: with 10 px
instead of 6 px, two of the seven results drop by 9 and 21 points, because part of the
wound is lost. Use the same settings for all images of an experiment.

**Confluence.** This assay is much more sensitive. The table shows the confluence of
the sample images with default settings and after one change:

| Image | Default | Offset −0.5 % | Offset +0.5 % | Local contrast evened out |
| --- | ---: | ---: | ---: | ---: |
| 01 | 45.0 % | 51.5 % | 39.0 % | 51.3 % |
| 02 | 17.5 % | 29.4 % | 14.0 % | 35.1 % |
| 03 | 35.4 % | 42.5 % | 29.9 % | 41.3 % |
| 04 | 37.0 % | 41.3 % | 32.8 % | 44.2 % |

Whether to even out the local contrast depends on the images:

- **Off, the default,** suits sparse cultures. Image 02 has few cells, and evening out the
  contrast amplifies the noise between them until it looks like texture. The outline then
  includes large empty areas.
- **On** suits uneven lighting. Image 03 has a dark corner where the default settings miss
  some of the cells.

**Nearly empty images give results that are far too high, up to 100 %.** The `Mean`
threshold is the average texture of the image. If there are hardly any cells, this is
the noise of the background, which is then taken for cells. In simulated images this
happened when cells covered less than about 5 % of the image, or 10 % with strong noise.
A threshold offset of +1 % corrected it. The original program had the same limitation.

The program warns about such images. It repeats the analysis with a threshold offset of
1 % and without evening out the contrast, and marks the result if less than half of the
cells remain. In 320 simulated analyses this found every result that was far too high.
With default settings there is no warning for the four sample images. The check works
only in `Borders` mode, and it can also warn about correct results if the cells are pale
or the image is strongly blurred. It does not change the result.

Compare only results obtained with the same settings.

## Cell counter

The counter looks for bright cells on a dark background. Use `Invert` for dark cells.

![The steps of the cell counter](images/steps_cells.jpg)

*From left to right: original, inverted image, separated cells, and their outlines.*

1. **Centres.** The first threshold (*Separating touching cells*) gives bright areas.
   For each of their pixels, the program finds the distance to the edge of the area.
   Cells have their centres where this distance is largest within the
   `Separation radius`. Centres closer than `Min. distance` are merged.
2. **Cells.** The second threshold (*Outlining cells*) gives the full extent of the
   cells. Areas grow from the centres until they fill it or meet (watershed).
3. **Debris.** Objects smaller than `Min. cell area` are counted as debris.

The standard deviation of the cell area is that of the counted cells themselves
(divided by *n*, not *n* − 1).

### Limitations

- **Edge of the image.** Cells centred closer to the edge than `Min. distance` are not
  counted, and do not add to the covered area.
- **Elongated cells** with straight parallel sides can be split into many parts. A larger
  `Min. distance` reduces this, but excludes more cells at the edge of the image. The
  separation radius has little effect here.
- **Cells of very different size.** Objects thinner than a tenth of the thickest one are
  ignored: they are counted neither as cells nor as debris. One large bright artefact
  can hide small cells.
- **Covered area** includes only counted cells, without the lines that separate them. It
  is not the same as the result of the confluence assay.

## Comparison with the original program

Version 1.0 is a rewrite of a program from 2019. Its results were compared with the
reports saved in the folder `Sample Images` at that time:

- **Wounds.** The area of the seven wounds differs by at most 0.1 percentage points.
- **Confluence.** There is no report from 2019. With local contrast evened out, as was the
  default then, the results equal those of the original code running on current libraries.
- **Cells.** The original photographs are lost. Only copies with outlines drawn on them
  remain, from which the photographs were restored approximately. They give 2014 cells
  instead of 2016, and 437 instead of 435. The restoration alone changes the counts by
  a few percent, so this is a plausibility check rather than a proof.

The original code was run with current versions of its libraries, adjusted where their
behaviour is known to have changed. It was not run with the versions from 2019.

The tests in [`test_legacy_results.py`](../tests/test_legacy_results.py) repeat the
comparison. No result has been validated against manual counts or measurements.

## References

1. Otsu N. A threshold selection method from gray-level histograms. *IEEE Transactions
   on Systems, Man, and Cybernetics* 9, 62–66 (1979).
2. Prewitt J. M. S., Mendelsohn M. L. The analysis of cell images. *Annals of the New
   York Academy of Sciences* 128, 1035–1053 (1966).
3. Van der Walt S. et al. scikit-image: image processing in Python. *PeerJ* 2, e453
   (2014). The library used for most of the steps above.

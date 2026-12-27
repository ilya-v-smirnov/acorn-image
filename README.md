# Acorn Image

A desktop program (Python, Tkinter, scikit-image) that measures cells in JPEG micrographs: the wound
healing (scratch) assay, cell counting and confluence. Every result is drawn on the image so that it can
be checked, and saved as a CSV table together with the settings used.

![Main window](docs/images/window_main.png)

| Task | Window | Result |
| --- | --- | --- |
| [Wound healing assay](#wound-healing-assay) | Wound Assay | Wound area and mean width |
| [Cell counting](#cell-counting) | Cell Counter | Number and size of cells |
| [Confluence estimation](#confluence-estimation) | Cell Confluent | Share of the image covered by cells |

Images can be processed one at a time or a whole folder at once. The
[project summary](docs/project-summary.md) describes the experiments the program was used for.

## Quick start

Python 3.12 or newer with Tkinter:

```
python -m pip install -r requirements.txt
python acorn_app.py
```

Then open one of the folders in [Sample Images](Sample%20Images/README.md) with the first **Browse** button.

## Tasks

### Wound healing assay

Measures the cell-free gap left by a scratch in a cell layer, to follow how cells migrate
into it.

![Wound Assay](docs/images/window_wound.png)

The window shows the corrected image, the signal along one row of it (move the slider to
choose the row; the dotted line is the threshold) and the outlined wound.

Results:

- **wound_area**: wound area, percent of the image;
- **wound_width**: wound area divided by the image height, in pixels. This is the mean
  width of a wound that runs vertically from the top to the bottom of the image.

Main settings (Wound Parameters):

| Setting | Meaning |
| --- | --- |
| Mode | `Borders`: cells are found by their texture, for unstained cells. `Contrast`: cells are darker than the background, for stained cells |
| Binary filter, Offset, % | How the threshold is chosen (Mean, Otsu or Minimum) and shifted |
| Equal. exposure | Evens out local contrast |
| Disk Radius | Gaps and specks thinner than this are smoothed away |
| Min wound, % | Smaller free areas are treated as gaps between cells |
| Min objects, % | Smaller objects inside the wound are ignored |

### Cell counting

Counts cells that are brighter than the background, such as fluorescently labelled cells,
and separates cells that touch. For dark cells tick **Inverse Image**.

![Cell Counter](docs/images/window_adhesion.png)

The window shows the corrected image, the debris and the outlined cells.

Results:

- **N_objects**, **N_debris**, **N_cells**: all objects, those smaller than the size
  threshold, and the rest;
- **mean_cell_size**, **sd_cell_size**: mean cell area and its standard deviation, in pixels;
- **confl**: percent of the image covered by the counted cells.

Main settings (Cell Counting Parameters):

| Setting | Meaning |
| --- | --- |
| Binary filter, Binary offset, % | Threshold used to separate touching cells |
| Mask filter, Mask offset, % | Threshold used to outline the cells |
| Min distance | Smallest distance between the centres of two cells. Cells centred closer than this to the image edge are not counted |
| Disk radius | Area within which a cell has one centre. Increase it if single cells are split |
| Size threshold | Smaller objects are counted as debris, in pixels |

The `Minimum` filter needs cells that stand out clearly from the background. If it fails,
choose `Otsu`.

### Confluence estimation

Estimates what share of the image is covered by cells.

![Cell Confluent](docs/images/window_confluence.png)

The window shows the corrected image, the signal along one row and the outlined cells.

Result:

- **confluent**: percent of the image covered by cells.

The settings are those of the wound healing assay, with other defaults; **Free space, %**
takes the place of Min wound. On images with few cells **Equal. exposure**, which is on by
default, can take empty areas for cells and overestimate confluence. Check the outline.

## Usage

Choose the task in the main window. Then:

1. Press the first **Browse** button and choose the folder with images. Tick **Recursive**
   to include its subfolders.
2. Choose an image in **File** and press **APPLY**. **Next** and **Previous** step through
   the folder.
3. Check the outline. If it is wrong, change the settings and press **APPLY** again.
4. Press **Add to Report**, or **Apply ALL** to process every image with the same settings.
5. Press **View Report** to see the table and **Save Report** to save it as CSV. The file
   uses semicolons and decimal commas.

Other functions:

- **Image Correction** sets the colour channel, brightness, contrast, blur and inversion.
- **Save images** saves outlined copies of the images added to the report to the working
  directory, chosen with the second **Browse** button.
- **Additional Properties** sets the width and colour of the outline.
- **View Images**, or a click on a picture, opens it in a larger window.
- The windows of the assays can be resized by dragging their borders or maximized.
  Pictures, text and spacing change together, so the proportions stay the same.

## Sample images

Sample images for all three tasks are in the folder
[Sample Images](Sample%20Images/README.md). For those in `Adhesion`, set **Binary filter**
to `Otsu`.

## Limitations

- Check the outlines, and use the same settings for all images of an experiment.
- The results have not been compared with manual counts.
- Areas and widths are in pixels or percent of the image; the program does not convert them to µm.

## History

- **2019.** Written by Ilya Smirnov in the Hybridoma Technology Laboratory of the Russian Research Center
  for Radiology and Surgical Technologies, to replace an earlier R script with a program that colleagues
  could use. It measured the migration of EA.hy926 endothelial cells and the adhesion of CFSE-labelled
  monocytic cells to them. The image analysis in
  [Stolbovaya et al., 2020](https://doi.org/10.1134/S1990519X20010095) was done with the earlier R script,
  not with this program.
- **2026.** Updated with AI coding assistance (Claude) to run on current versions of the libraries, to fit
  scaled screens and resize, and to fix several bugs. On the seven sample wound images, the wound areas
  agree with those saved by the 2019 version (`Sample Images/Wounds/Results/report.csv`) within
  0.1 percentage points.

## Author

Ilya V. Smirnov ([ORCID 0000-0002-1341-825X](https://orcid.org/0000-0002-1341-825X)). Questions and bug
reports: [GitHub issues](https://github.com/ilya-v-smirnov/acorn-image/issues).

## License

MIT, see [LICENSE](LICENSE).

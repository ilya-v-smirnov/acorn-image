# acorn-image

DESCRIPTION
===========

Acorn Image is a desktop program that measures cells in JPEG micrographs. It performs
three tasks, each in its own window:

| Task | Window | Result |
| --- | --- | --- |
| [Wound healing assay](#wound-healing-assay) | Wound Assay | Wound area and mean width |
| [Cell counting](#cell-counting) | Cell Counter | Number and size of cells |
| [Confluence estimation](#confluence-estimation) | Cell Confluent | Share of the image covered by cells |

![Main window](docs/images/window_main.png)

Images can be processed one at a time or a whole folder at once. Every result is drawn on
the image, so that it can be checked, and can be saved as a table together with the
settings used.

See also the [project summary](docs/project-summary.md), which describes the experiments
the program was used for.


TASKS
=====

Wound healing assay
-------------------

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

Cell counting
-------------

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

Confluence estimation
---------------------

Estimates what share of the image is covered by cells.

![Cell Confluent](docs/images/window_confluence.png)

The window shows the corrected image, the signal along one row and the outlined cells.

Result:

- **confluent**: percent of the image covered by cells.

The settings are those of the wound healing assay, with other defaults; **Free space, %**
takes the place of Min wound. On images with few cells **Equal. exposure**, which is on by
default, can take empty areas for cells and overestimate confluence. Check the outline.


USAGE
=====

To start the application, run:

    python acorn_app.py

and choose the task in the main window. Then:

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

Sample images for all three tasks are in the folder
[Sample Images](<Sample Images/README.md>). For those in `Adhesion`, set **Binary filter**
to `Otsu`.


REQUIREMENTS
============
Python 3.12 or newer with Tkinter, and the libraries in `requirements.txt`:

    python -m pip install -r requirements.txt

The program was written in 2019 for Python 3.7.


AUTHOR INFORMATION
==================

Ilya V Smirnov, 2019
Hybridoma Technology Laboratory, Russian Research Center for Radiology and Surgical Technologies named after acad. A.M. Granov.

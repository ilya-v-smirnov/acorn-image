# Acorn Image

*[Русская версия](README.ru.md)*

A desktop program that measures cells in microscopy images. It handles whole folders at
once, shows what it measured on every image, and saves the results as a table.

| Assay | Measures |
| --- | --- |
| **Wound healing** | Area and mean width of the cell-free gap |
| **Confluence** | Share of the image covered by cells |
| **Cell counter** | Number and size of cells, including cells that touch |

![Acorn Image measuring wounds](docs/images/window_wound.jpg)

## Features

- The outline of the measured area is drawn on the image, so every result can be checked.
- A damaged image does not stop the analysis of the others.
- Reports contain the settings used for each result.
- Results in micrometres if the pixel size is known.
- JPEG, PNG, TIFF and BMP images, including 16-bit gray ones.
- The analyses can be used from Python without the window.

## Installation

You need [Python](https://www.python.org/downloads/) 3.12 or newer. Download this project
and run in its folder:

```
python -m pip install .
```

Then start the program:

```
acorn-image
```

If the command is not found, use `python -m acorn_image`. To try it, open one of the
folders in `Sample Images`.

## Documentation

- [User guide](docs/user-guide.md): how to analyse images, and what to do if the outline
  is wrong
- [How the measurements work](docs/algorithms.md): algorithms, reliability and limitations
- [Changelog](CHANGELOG.md)

## Before you publish results

Check the outlines, and use the same settings for all images of an experiment. The
measurements have been compared with those of the original version of this program, but
not with manual counts. The confluence assay is sensitive to its settings, as
[explained here](docs/algorithms.md#how-reliable-is-it).

## Development

```
python -m pip install --upgrade pip
python -m pip install -e . --group dev
python -m pytest
ruff check src tests docs packaging
mypy
```

The code consists of `acorn_image.core`, the analyses without any interface, and
`acorn_image.gui`, the window built with PySide6. Run `python docs/make_images.py` to
update the pictures in the documentation.

To build a Windows program that runs without Python, use a new virtual environment, so that
only the necessary libraries are included:

```
python -m pip install --upgrade pip
python -m pip install . --group build
python packaging/build_windows.py
```

The result is the folder `dist/Acorn Image` and a ZIP file of it.

## Author

Ilya V. Smirnov. The first version was written in 2019 at the Hybridoma Technology
Laboratory, Russian Research Center for Radiology and Surgical Technologies named after
acad. A. M. Granov.

To cite the program, use the data in [CITATION.cff](CITATION.cff).

## Licence

[MIT](LICENSE). The program icon and the photographs, in `Sample Images` and in the
pictures of the documentation, are not covered by this licence.

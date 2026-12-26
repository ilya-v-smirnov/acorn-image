# acorn-image

DESCRIPTION
===========

This program allows cell counting (Cell Counter), estimation of wound size for the wound
healing assay (Wound Assay) and estimation of confluence (Cell Confluent) in JPEG photos.

![Wound Assay](docs/images/window_wound.png)

[Project summary and experiments](docs/annotation.ru.md) (in Russian).


AUTHOR INFORMATION
==================

Ilya V Smirnov, 2019
Hybridoma Technology Laboratory, Russian Research Center for Radiology and Surgical Technologies named after acad. A.M. Granov.


REQUIREMENTS
============
Python 3.12 or newer with Tkinter, and the libraries in `requirements.txt`:

    python -m pip install -r requirements.txt

The program was written in 2019 for Python 3.7.


USAGE
=====

The windows of the assays can be resized by dragging their borders or maximized. Pictures,
text and spacing change together, so the proportions of the window stay the same.

To start the application, run:

    python acorn_app.py

Sample images are in the folder [Sample Images](<Sample Images/README.md>).

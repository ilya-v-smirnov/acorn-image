# acorn-image

DESCRIPTION
===========

This program counts cells (Cell Counter), estimates wound size in the wound healing assay (Wound Assay) and measures confluence (Cell Confluent) in microscopy images.

A new version is in progress: the analysis is being separated from the graphical interface, which will move to PySide6. See [CHANGELOG.md](CHANGELOG.md).


AUTHOR INFORMATION
==================

Ilya V Smirnov, 2019
Hybridoma Technology Laboratory, Russian Research Center for Radiology and Surgical Technologies named after acad. A.M. Granov.


REQUIREMENTS
============
Python 3.12 or newer. To install the dependencies, run in the project folder:

    python -m pip install -e ".[legacy]"


USAGE
=====

To start the application, run:

    python acorn_app.py


DEVELOPMENT
===========

    python -m pip install -e . --group dev
    python -m pytest
    ruff check src tests tools
    mypy

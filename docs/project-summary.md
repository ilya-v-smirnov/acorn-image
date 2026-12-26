# Acorn Image: project summary

Acorn Image is a desktop program for measurements on micrographs of cells (JPEG). It
processes images one at a time or a whole folder at once, outlines what it has measured
and saves the results, together with the settings used, as a CSV table.

| Assay | Measures | Used for |
| --- | --- | --- |
| **Wound Assay** | Area and mean width of the cell-free strip | Migration of endothelial cells |
| **Cell Counter** | Number and size of cells, including cells that touch | Adhesion of monocytic cells to endothelium |
| **Cell Confluent** | Share of the image covered by cells | Not part of the protocols described here |

The program was written in Python (Tkinter, scikit-image) in 2019 at the Hybridoma
Technology Laboratory of the Russian Research Center for Radiology and Surgical
Technologies named after acad. A.M. Granov.

![Main window](images/window_main.png)

## Experiments

All experiments used the endothelial cell line EA.hy926 in 96-well plates. This section
describes how they were set up. Their results and conclusions are not part of this summary.

### 1. Migration of endothelial cells (wound healing assay)

A vertical scratch (the "wound") is made in a cell monolayer with a 200 µl pipette tip
and photographed. The cells are incubated for 22 hours, stained with crystal violet and
photographed again. Cells that migrate into the free strip gradually close it.

The assay was run in two versions:

- **Monoclonal antibodies.** Wells are coated with 1 % gelatin, and the cells (35,000 per
  well) are grown for about 20 hours to a monolayer. After the scratch, medium with the
  antibodies is added according to the plate layout. Images are taken on an Axio Zeiss
  microscope with an AxioCam MRm camera and a 5× objective, three fields per well.
- **Secretory factors of placentas.** Supernatants of placental tissue are diluted
  twofold in series and added after the scratch, at a final serum concentration of 2.5 %.
  Controls have 0, 2.5 and 10 % serum. Each sample is run in triplicate and imaged with a
  10× objective, two or three fields per well.

![Measuring a wound](images/window_wound.png)

*Wound Assay: corrected image, profile along the selected row, outline of the wound and
its area. The image is from `Sample Images/Wounds`.*

### 2. Adhesion of monocytic cells to endothelium

The endothelial cells are incubated for a day with antibodies against endoglin (clones
2C8, 3A7, 4C9, 4E4 and 5H7; 5 µg/ml), with the antibodies and TGF-beta (1 ng/ml), or
under control conditions. THP-1 or U-937 cells labelled with the fluorescent dye CFSE
(about 100,000 per well) are then added for 1 hour, and the cells that have not attached
are washed off. Three fields are photographed in every well. The number of fluorescent
cells that remain reflects adhesion.

The experiments were run on 20 September and 3, 4 and 11 October 2018: the first two
without TGF-beta, the last two with it.

![Counting attached cells](images/window_adhesion.png)

*Cell Counter on an image from `Sample Images/Adhesion` (experiment of 4 October 2018):
channel Green, Binary filter Otsu, other settings at their defaults. Very faint cells are
not counted with these settings.*

The sample images are one field of one well for each condition. The numbers in the picture
show how the program works and say nothing about the effect of the antibodies or TGF-beta.

### Estimating confluence

![Estimating confluence](images/window_confluence.png)

*Cell Confluent on an image from `Sample Images/Confluent`.*

## Before interpreting results

- Check the outlines, and use the same settings for all images of an experiment.
- The results have not been compared with manual counts.
- Cell Confluent has **Equal. exposure** switched on by default. On images with few cells
  it can take empty areas for cells and overestimate confluence; compare with the setting
  switched off.
- For cells stained with crystal violet, choose **Mode: Contrast** and
  **Binary filter: Otsu** in the Wound Assay.

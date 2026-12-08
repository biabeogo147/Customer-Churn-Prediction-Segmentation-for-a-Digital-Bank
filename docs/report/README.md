# Capstone Report

The English report follows the eight modules in the [Capstone assignment](../../Customer%20Churn%20Prediction%20%26%20Segmentation%20for%20a%20Digital%20Bank.pdf). Chapters 1–3 document the business problem, the seed 42 analysis, and the cleaning results. Use the [team backlog](../project-management/BACKLOG.md) to coordinate the remaining drafts.

## Build the PDF

Run from this directory with TeX Live, XeLaTeX, and `latexmk` available.

```sh
latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build main.tex
```

The preview is `build/main.pdf`. Edit the cover fields in [cover.tex](cover.tex) and the module headings or chapter drafts in [chapters](chapters/). The cover uses the HUST/SoICT styling and logo from the supplied WikiPulse template.

## Regenerate the figures

Run from this directory with Python, NumPy, pandas, and Matplotlib available.

```sh
python build_figures.py
```

The script uses the existing EDA summaries and the repository's cleaned seed 42 tables. It writes the two English vector figures to [assets](assets/). The standard LaTeX build uses these generated files.

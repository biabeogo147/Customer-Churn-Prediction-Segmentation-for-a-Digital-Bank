# Capstone Report

The English report follows the eight modules in the Capstone assignment. Chapters 1–7 cover the business problem, the seed 42 data and EDA, cleaning, feature engineering, modeling, the local demo and the simulated Q2 monitoring exercise. Appendix A records the fold-level results, test uncertainty, holdout groups, cluster profiles and retention scenarios. The team backlog tracks the final presentation and submission. [Capstone assignment](../../Customer%20Churn%20Prediction%20%26%20Segmentation%20for%20a%20Digital%20Bank.pdf) · [Team backlog](../project-management/BACKLOG.md)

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

## Regenerate Module 4–5 evidence

Run the Module 4–5 and audit commands from the project root. The classification audit builds the alternate histories used by the segmentation audit. It uses the saved customer split, model artifacts and reference seed 42 snapshot. [Project commands](../../AGENTS.md#chạy-module-45)

From `docs/report`, format the audit CSVs into LaTeX source and rebuild the PDF.

```sh
python build_audit_evidence.py
latexmk -xelatex -interaction=nonstopmode -halt-on-error -outdir=build main.tex
```

The appendix and Chapters 4–5 read the generated tables from `assets/audit` and the audit figures from the Module 5 output folders. [Source tables and figures](../../04_model_development/output/audit/README.md)

## Regenerate Module 6–7 evidence

Run the local Compose demo and the monitoring job from the project root. The job writes the simulation tables and the figure used in Chapter 7. The screenshot images show the reference demo running locally. [Demo](../../05_model_deployment/README.md) · [Monitoring outputs](../../06_model_monitoring/README.md)

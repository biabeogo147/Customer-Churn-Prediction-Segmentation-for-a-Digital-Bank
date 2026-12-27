# Capstone Report

The English PDF follows the eight modules in the Capstone assignment and can be read independently. The Executive Summary states the decision context. Chapters 1–7 cover the business problem, the seed 42 data and EDA, cleaning, feature engineering, modeling, the public AWS demo and simulated Q2 monitoring. Chapter 8 gives retention actions and KPIs by segment, limitations and a pilot design. Appendix A records the model and segmentation evidence. Appendix B contains the data dictionary, outcome generation, additional EDA and monitoring coverage and thresholds. [Capstone assignment](../../Customer%20Churn%20Prediction%20%26%20Segmentation%20for%20a%20Digital%20Bank.pdf) · [Team backlog](../project-management/BACKLOG.md)

The summary and recommendations use the seed 42 EDA and the saved model, campaign and monitoring results. [EDA comparison](../../02_data_cleaning/eda/EDA_BEFORE_AFTER.md) · [Module 4–5 evidence](../../04_model_development/output/audit/README.md) · [Q2 monitoring results](../../06_model_monitoring/README.md)

## Build the PDF

Run from this directory with TeX Live, XeLaTeX, and `latexmk` available.

```sh
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

The build writes [main.pdf](main.pdf) alongside `main.tex` so Git can track the report. The [latexmk configuration](.latexmkrc) puts auxiliary files in the ignored `build/` directory. The editable report uses the HUST/SoICT cover from the supplied WikiPulse template. [Cover source](cover.tex) · [Chapter sources](chapters/)

## Regenerate the figures

Run from this directory with Python, NumPy, pandas, and Matplotlib available.

```sh
python build_figures.py
```

Run the Kaggle profile EDA and the standard monitoring job from the project root before regenerating the report assets. The script uses their outputs and the cleaned seed 42 tables to write the EDA figures, monitoring distribution plot and monitoring table rows to [assets](assets/). Edit monitoring table captions, headings and layout in [Appendix B](chapters/data-and-monitoring-evidence.tex).

## Edit the diagrams

Edit the Draw.io sources and export the whole folder from this directory with Draw.io Desktop. Use the executable path for your installation in place of `draw.io` when needed.

```sh
draw.io --export --format pdf --crop --border 5 --theme light --output assets/diagrams assets/diagrams
```

The LaTeX build includes the exported vector PDFs. Keep the source and export together when updating a diagram, and use approved terminology for its labels and caption. [Editable diagrams](assets/diagrams/) · [Approved terminology](TERMINOLOGY.md)

## Regenerate Module 4–5 evidence

Run the Module 4–5 and audit commands from the project root. The classification audit builds the alternate histories used by the segmentation audit. It uses the saved customer split, model artifacts and reference seed 42 snapshot. [Project commands](../../AGENTS.md#chạy-module-45)

From `docs/report`, format the audit CSVs into LaTeX source and rebuild the PDF.

```sh
python build_audit_evidence.py
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

Chapters 4–5 and Appendix A read the generated table rows from `assets/audit` and the audit figures from the Module 5 output folders. Edit table captions, headings, notes and layout in the chapter sources. [Chapter sources](chapters/) · [Source tables and figures](../../04_model_development/output/audit/README.md)

## Regenerate Module 6–7 evidence

Run the local Compose demo and the monitoring job from the project root. The job writes the simulation tables and the figure used in Chapter 7. The screenshot images show the reference demo running locally. [Demo](../../05_model_deployment/README.md) · [Monitoring outputs](../../06_model_monitoring/README.md)

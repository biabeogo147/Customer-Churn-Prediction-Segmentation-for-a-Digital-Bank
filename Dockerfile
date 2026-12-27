FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --system --uid 10001 --create-home appuser
WORKDIR /app

FROM base AS api
ENV OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MPLCONFIGDIR=/tmp/matplotlib
COPY 05_model_deployment/requirements-api.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm -f /tmp/requirements.txt
COPY --chown=10001:10001 00_data_generation/generate_synthetic.py ./00_data_generation/
COPY --chown=10001:10001 03_feature_engineering/ ./03_feature_engineering/
COPY --chown=10001:10001 04_model_development/*.py ./04_model_development/
COPY --chown=10001:10001 04_model_development/output/splits.csv ./04_model_development/output/
COPY --chown=10001:10001 04_model_development/output/targets/ ./04_model_development/output/targets/
COPY --chown=10001:10001 04_model_development/output/classification/ ./04_model_development/output/classification/
COPY --chown=10001:10001 04_model_development/output/segmentation/ ./04_model_development/output/segmentation/
COPY --chown=10001:10001 05_model_deployment/*.py ./05_model_deployment/
COPY --chown=10001:10001 06_model_monitoring/*.py ./06_model_monitoring/
USER 10001
CMD ["python", "-m", "uvicorn", "api:app", "--app-dir", "05_model_deployment", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS dashboard
COPY 05_model_deployment/requirements-dashboard.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm -f /tmp/requirements.txt
COPY --chown=10001:10001 .streamlit/config.toml ./.streamlit/config.toml
COPY --chown=10001:10001 05_model_deployment/dashboard*.py ./05_model_deployment/
COPY --chown=10001:10001 05_model_deployment/assets/favicon.png ./05_model_deployment/assets/
USER 10001
CMD ["python", "-m", "streamlit", "run", "05_model_deployment/dashboard.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]

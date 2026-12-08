# Local Silent Churn demo

Run from `Capstone_Project` with Docker Desktop running.

```sh
docker compose up --build -d
docker compose ps
```

- [Dashboard](http://localhost:8501)
- [FastAPI OpenAPI reference](http://localhost:8000/docs)
- [FastAPI readiness](http://localhost:8000/health)

Overview and Campaign Planner use the 1,500 held-out Experiment B customers. Customer 360 can look up any of the 10,000 snapshot IDs. The score and segment come from the saved Module 5 pipelines. The interface identifies the scenario and snapshot date. The default campaign is a retrospective simulation, with expected contribution reported alongside observed synthetic outcomes.

The Monitoring page reads `06_model_monitoring/output/monitoring.json`. Regenerate the June 2025 scenarios with the same API image.

```sh
docker compose run --rm monitor
```

The API mounts the monitoring evidence read-only and serves the latest completed result. The one-off generator writes in the same directory. To stop the demo, run `docker compose down`.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Readiness after loading and validating the model artifacts |
| `GET /overview` | Held-out B results and segment counts |
| `GET /customers/{customer_id}` | Frozen score, customer context and monthly history |
| `POST /retention/simulate` | Four policies at the requested assumptions and budget |
| `GET /monitoring?scenario=normal` | Scenario evidence for `normal`, `telemetry` or `financial` |

Example campaign payload uses rates as fractions.

```json
{"budget": 150, "cost_eur": 6, "margin": 0.0025, "relative_effect": 0.20}
```

For the source-level tests, use a Python 3.12 environment and install the training and demo dependencies and HTTPX. Run from `Capstone_Project`.

```sh
python -m pip install -r 04_model_development/requirements.txt -r 05_model_deployment/requirements-api.txt -r 05_model_deployment/requirements-dashboard.txt httpx==0.28.1
python -m pytest -q
```

Reference screenshots from the local demo are available for [Overview](../docs/report/assets/module67/overview.png), [Customer 360](../docs/report/assets/module67/customer.png), [Campaign Planner](../docs/report/assets/module67/campaign.png) and [Monitoring](../docs/report/assets/module67/monitoring.png).

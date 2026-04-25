# Mandrill Cloud Monitoring Dashboard

A portfolio-ready cloud operations dashboard built with Dash. The application presents EC2 inventory, cost analysis, sprint burndown tracking, and vulnerability summaries through a single multi-module interface.

## Portfolio Mode

This repository is configured to run in `portfolio` mode by default.

- No live AWS, S3, or JIRA calls are required
- All dashboard modules use local demo datasets
- Sensitive company-specific configuration has been replaced with placeholders

To run the showcase version:

```powershell
cd src
python cloud_dashboard.py
```

Open `http://localhost:8050`.

## Features

- EC2 instance overview with account and region context
- Cost monitoring with account summaries and detailed charts
- JIRA burndown charts for active sprints
- Vulnerability dashboard with repository drill-down
- Docker support for containerized runs

## Project Structure

```text
.
├─ src/
│  ├─ cloud_dashboard.py
│  ├─ ec2_module.py
│  ├─ cost_module.py
│  ├─ cost_grid.py
│  ├─ jira_module.py
│  ├─ jira_calculate.py
│  ├─ vulnerability_module.py
│  ├─ portfolio_demo.py
│  ├─ aws_accounts_config.json
│  └─ s3_config.json
├─ lambda/
│  ├─ csv_to_parquet/
│  └─ jira_exporter/
├─ Dockerfile
├─ docker-compose.yml
└─ requirements.txt
```

## Local Run

From the repository root:

```powershell
python -m pip install -r requirements.txt
cd src
python cloud_dashboard.py
```

## Docker Run

```bash
docker build -t mandrill-cloud-monitoring-dashboard .
docker run -d --name mandrill-cloud-monitoring-dashboard -p 8050:8050 mandrill-cloud-monitoring-dashboard
```

## Optional Live Mode

If you want to reconnect the app to live services later, you will need to:

1. Provide your own AWS and S3 credentials in the config files under `src/`
2. Supply valid JIRA credentials if you want to regenerate sprint data
3. Start the app with `PORTFOLIO_OFFLINE_MODE=0`

Example PowerShell session:

```powershell
$env:PORTFOLIO_OFFLINE_MODE="0"
cd src
python cloud_dashboard.py
```

Do not commit real credentials back into this repository.

## Notes

- The Lambda folders are kept for architecture reference and historical context
- The committed config files are placeholders only
- This repository is intended for demonstration, not production monitoring

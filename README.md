# amz_scraper (Yuwen Scraper)

A production-oriented Amazon scraping system and Python package.

This repo contains:
- `yuwen_scraper/`: a reusable Python package that exposes a small set of scraping APIs (listing / reviews / BSR / search ranking)
- `app.py`: a FastAPI service that wraps scraping + task processing
- `workers/`: background workers (including RabbitMQ-based distributed workers)
- `utils/`: shared infrastructure (WebDriver management, throttling, logging, backups, etc.)

## Features

- Multi-market support (US/UK/DE/FR/IT/ES/CA/JP/MX/IN)
- Listing details scraping (price, availability, ratings, etc.)
- Reviews scraping
- BSR (Best Sellers Rank) scraping
- Keyword search ranking scraping
- Queue/worker architecture for scale (RabbitMQ utilities + worker)
- Centralized logging (rotating logs) and operational tooling
- Configurable throttling with jitter (anti-rate-limit pacing)

## Requirements

- Python 3.8+ (Docker image uses Python 3.11)
- Google Chrome / Chromium (required for Selenium-based flows)
- Optional services (depending on how you run it):
  - Redis (used by the Docker Compose setup)
  - RabbitMQ (only needed for distributed task processing)

## Quick Start (Local)

1) Install dependencies:

```bash
pip install -r requirements/requirements.txt
```

2) Install the package in editable mode:

```bash
pip install -e .
```

3) Prepare your config (DO NOT commit secrets):

```bash
cp config/server_config.example.json config/server_config.json
# edit config/server_config.json
```

4) Run the lightweight API for the `yuwen_scraper` package (recommended for local testing):

```bash
python start_yuwen_scraper_api.py
# http://localhost:8080/docs
```

## Run the Full FastAPI App

```bash
python app.py
# default: http://localhost:5001/docs
```

## Docker (App + Worker)

The repository includes a Docker setup for running the API app and a worker container.

```bash
docker-compose up -d --build
```

- App: `http://localhost:5001`
- Logs are mounted to `./logs`

Note on ports:
- `app.py` defaults to `PORT=5001`
- `docker-compose.yml` currently maps `5001:5000`

If you use Docker Compose as-is, set `PORT=5000` for the `scraper-app` service, or update the port mapping to `5001:5001`.

## Configuration & Security

- Runtime config files may contain credentials (Amazon login, proxy, webhooks, cloud storage keys).
- Keep secrets out of git.

Recommended workflow:
- Use the sanitized templates under `config/` as examples.
- Create your local runtime config files (e.g., `config/server_config.json`, `server_config.docker.json`) and keep them untracked.

## Python Usage

See `examples/basic_usage.py` for runnable examples.

```python
import yuwen_scraper

listing = yuwen_scraper.get_listing(asin="B08N5WRWNW", country="US")
print(listing["title"], listing.get("current_price"))
```

## Docs

Most detailed docs live under `docs/`:
- `docs/README.md` (original full documentation)
- `docs/PROJECT_STRUCTURE.md`
- `docs/RABBITMQ_INTEGRATION.md`

## License

No license file is included in this repository. If you plan to open-source it, add an appropriate license.

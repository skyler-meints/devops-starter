# devops-starter

The starter app for the Omaha Data Science Academy DevOps certificate. It's a small inventory
API with the same pieces as the app from the Cloud API class: FastAPI, a Postgres database, and
MinIO object storage. You don't need to have taken that class.

You'll grow this repo through the program:

| Course | You add |
|--------|---------|
| Course 1: Command Line, Git & Containers | a Dockerfile, an `api` service in Compose, a CI workflow |
| Course 2: Cloud Deployment & Infrastructure as Code | Terraform, a deployment pipeline to AWS |
| Course 3: Production Operations & Observability | logging, metrics, alarms, a managed database |

## What it does

| Endpoint | Does |
|----------|------|
| `GET /` | app name and version |
| `GET /health` | `200 {"status": "ok", "database": "ok", "storage": "ok"}`, or `503` with `"degraded"` and which check failed |
| `GET /items` | every item |
| `POST /items` | create an item: `{"name": "helmet", "quantity": 12}` |
| `GET /items/{id}` | one item |
| `POST /items/{id}/photo` | upload a photo (multipart form field `file`), stored in MinIO |
| `GET /items/{id}/photo` | download it |

Items live in the Postgres table `items`, which the app creates the first time it connects.
Photos live in the MinIO bucket `item-photos`, also created on first use.

## Layout

```text
app/
  main.py      the API
  db.py        the items table (psycopg)
  storage.py   the photo bucket (boto3, S3-compatible)
  config.py    settings from environment variables
tests/
  test_api.py  tests with in-memory fakes; no database or MinIO needed
scripts/
  smoke-test.sh  calls every endpoint of a running app; fails on the first error
compose.yaml   Postgres and MinIO (you add the api service in course 1, class 6)
.env.example   every setting the app reads
```

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
docker compose up -d                       # start Postgres and MinIO
uv run uvicorn app.main:app --reload       # start the API on http://localhost:8000
bash scripts/smoke-test.sh                 # in another terminal
```

Open http://localhost:8000/docs for interactive API docs, and http://localhost:9001 for the MinIO
console (user `minioadmin`, password `minioadmin`).

Run the tests:

```bash
uv run pytest
```

Stop everything with `docker compose down`. Add `-v` to delete the data too.

## Settings

The app reads these environment variables. The defaults match `compose.yaml` with the app
running on your laptop.

| Variable | Default |
|----------|---------|
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/app` |
| `S3_ENDPOINT_URL` | `http://localhost:9000` |
| `S3_ACCESS_KEY` | `minioadmin` |
| `S3_SECRET_KEY` | `minioadmin` |
| `S3_BUCKET` | `item-photos` |

Inside Compose, `localhost` means the container itself. An `api` service must use the service
names instead: `@db:5432` and `http://minio:9000`.

These credentials are for local practice only. Never reuse them anywhere real.

## Why MinIO comes from Chainguard

MinIO's own Docker Hub image, `minio/minio`, was withdrawn in 2025. `compose.yaml` uses
Chainguard's free build of the same MinIO server, `cgr.dev/chainguard/minio`. The free tier
offers only the `latest` tag, so the version moves forward over time.

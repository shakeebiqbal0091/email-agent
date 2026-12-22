# Autonomous Email Agent

An email triage service that reads unread Gmail messages, classifies them with Claude, extracts key details, drafts replies, and records processing and estimated FTE savings. Emails above the criticality threshold are sent to a human approval queue; routine messages are automatically replied to.

## What it includes

- **Gmail ingestion:** polls the inbox for unread messages and extracts message text and PDF/DOCX attachment text.
- **AI processing:** classifies messages, scores criticality, extracts entities, and drafts replies using the Anthropic API.
- **Human approval:** review, edit, approve, or reject critical replies in the Streamlit dashboard or through the API.
- **Notifications:** optional WhatsApp (Twilio) and email (SendGrid) alerts for approvals.
- **Metrics:** records estimated minutes, FTE, and cost saved.
- **Services:** FastAPI backend, Celery worker and scheduler, Streamlit dashboard, PostgreSQL, and Redis.

## Before you start

- Python 3.10 or newer (the Docker image uses Python 3.11), or Docker with the Docker Compose plugin.
- A PostgreSQL database and Redis instance.
- An Anthropic API key.
- Gmail OAuth credentials and a refresh token with the Gmail `gmail.modify` scope to ingest messages and send replies.
- Optional: Twilio WhatsApp credentials and a SendGrid API key for notifications.

> **Caution:** Starting Celery Beat enables Gmail polling every two minutes. The worker marks fetched messages as read, and automatically sends replies to messages scored below `CRITICALITY_THRESHOLD` (default: 5). Test with a dedicated mailbox before enabling the scheduler on a real inbox. Email content and supported attachment text are sent to the Anthropic API for processing.

## Configuration

Create a local `.env` file from the template:

```powershell
Copy-Item .env.example .env
```

Replace the placeholder values before starting the services. Never commit `.env` or put real credentials in `.env.example`.

| Variable | Required | Description |
| --- | --- | --- |
| `DATABASE_URL` | Yes | SQLAlchemy PostgreSQL URL, for example `postgresql://user:password@localhost:5432/email_agent` for local processes. |
| `REDIS_URL` | Yes for Celery | Redis broker URL, for example `redis://localhost:6379/0`. |
| `GMAIL_CLIENT_ID` | Yes for Gmail | Google OAuth client ID. |
| `GMAIL_CLIENT_SECRET` | Yes for Gmail | Google OAuth client secret. |
| `GMAIL_REFRESH_TOKEN` | Yes for Gmail | Refresh token with the `gmail.modify` scope. |
| `GMAIL_USER_EMAIL` | Yes for sending | Gmail account address used as the sender. |
| `ANTHROPIC_API_KEY` | Yes for AI processing | Anthropic API key. |
| `TWILIO_ACCOUNT_SID` | Optional | Twilio account SID for WhatsApp alerts. |
| `TWILIO_AUTH_TOKEN` | Optional | Twilio auth token. |
| `TWILIO_WHATSAPP_FROM` | Optional | Twilio WhatsApp-enabled sender, usually prefixed with `whatsapp:`. |
| `OWNER_WHATSAPP_NUMBER` | Optional | Recipient number for WhatsApp alerts. |
| `SENDGRID_API_KEY` | Optional | SendGrid API key for email alerts. |
| `OWNER_EMAIL` | Optional | Recipient address for email alerts. |
| `DASHBOARD_URL` | Optional | Dashboard URL included in notifications; defaults to `http://localhost:8501`. |
| `API_BASE_URL` | Optional | API URL used by the dashboard; defaults to `http://localhost:8000` for local development. |
| `AVG_HANDLE_TIME_MINUTES` | Optional | Estimated manual handling time per email; defaults to `4`. |
| `WORK_HOURS_PER_FTE` | Optional | Work hours used in the FTE calculation; defaults to `8`. |
| `HOURLY_RATE_USD` | Optional | Hourly rate used in the estimated cost savings; defaults to `25`. |
| `CRITICALITY_THRESHOLD` | Optional | Scores at or above this value require approval; defaults to `5`. |

## Run with Docker Compose

The Compose setup runs PostgreSQL, Redis, the API, a Celery worker, and the dashboard. The scheduler is intentionally opt-in because it enables inbox processing and automatic replies.

1. Copy `.env.example` to `.env` and set your credentials. For the Compose network, use the service names for the database and Redis:

   ```dotenv
   DATABASE_URL=postgresql://user:password@postgres:5432/email_agent
   REDIS_URL=redis://redis:6379/0
   ```

   The Compose PostgreSQL service uses the development credentials `user` / `password`. Change them before using this setup beyond local development, and update `DATABASE_URL` to match.

2. Start PostgreSQL and Redis:

   ```powershell
   docker compose up -d postgres redis
   ```

3. Create the database tables:

   ```powershell
   docker compose run --build --rm --no-deps api python -c "from database import init_db; init_db()"
   ```

4. Start the API, worker, and dashboard:

   ```powershell
   docker compose up --build -d
   ```

5. When you are ready to enable Gmail polling and routine auto-replies, start the optional scheduler profile:

   ```powershell
   docker compose --profile automation up --build -d
   ```

Open the dashboard at <http://localhost:8501>, the API at <http://localhost:8000>, and interactive API documentation at <http://localhost:8000/docs>. Check logs with:

```powershell
docker compose logs -f api worker dashboard
```

Include `beat` in the logs when the automation profile is enabled. Stop the services with `docker compose down`; this keeps the PostgreSQL data volume. `docker compose down -v` also deletes that data.

## Run locally

These instructions use PowerShell and Docker Compose for PostgreSQL and Redis. If you already have those services running, skip the Compose infrastructure step.

1. Create and activate a virtual environment, then install dependencies:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env`. For local processes connecting to the Compose services, set:

   ```dotenv
   DATABASE_URL=postgresql://user:password@localhost:5432/email_agent
   REDIS_URL=redis://localhost:6379/0
   ```

   Fill in the required integration credentials as described above.

3. Start the local database and Redis if needed, then initialize the tables:

   ```powershell
   docker compose up -d postgres redis
   python -m dotenv run -- python -c "from database import init_db; init_db()"
   ```

4. In separate PowerShell terminals (with the virtual environment activated), start the API, worker, and dashboard:

   ```powershell
   python -m dotenv run -- uvicorn api.main:app --reload --host 127.0.0.1 --port 8000
   ```

   ```powershell
   python -m dotenv run -- celery -A workers.email_worker worker --loglevel=info --pool=solo
   ```

   ```powershell
   python -m dotenv run -- streamlit run dashboard/app.py
   ```

5. Only when ready to process the configured mailbox, start the scheduler in another terminal:

   ```powershell
   python -m dotenv run -- celery -A workers.email_worker beat --loglevel=info
   ```

The `--pool=solo` option is suitable for local Celery development on Windows. On Linux or macOS, the worker can be started without that option.

## API overview

- `GET /health` — API liveness check.
- `GET /emails/` — list emails; supports `status`, `category`, `is_critical`, `limit`, and `offset` filters.
- `GET /emails/pending-approval` — list emails awaiting approval.
- `GET /emails/{email_id}` — get an email and its reply draft.
- `POST /approvals/{email_id}/approve` — send the draft reply.
- `POST /approvals/{email_id}/edit` — send an edited reply.
- `POST /approvals/{email_id}/reject` — reject the draft without sending.
- `GET /fte/summary` and `GET /fte/logs` — retrieve savings metrics.

## Tests

With the virtual environment activated:

```powershell
python -m pytest
```

## Operational and security notes

- The API currently has no authentication and allows cross-origin requests. Do not expose it directly to the public internet; add authentication and restrict CORS before deployment.
- The database tables are initialized with `database.init_db()`. The repository does not currently include Alembic revision files.
- The Docker Compose PostgreSQL credentials are development defaults, not production credentials.
- Use a dedicated test Gmail account first. The worker marks fetched messages as read, and routine messages may receive an automatic reply once the scheduler is running.

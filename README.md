# AI Customer Support

An AI support agent that answers customer emails from a Gmail inbox. It reads each new message, answers from a knowledge base when it safely can, and hands everything else to a person.

The example business is **Harbor & Pine**, a home and outdoor store that sells paddle boards and shelving on Amazon.

![Tickets page with an escalated conversation and its proposed action](docs/images/tickets.png)

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Dashboard](#dashboard)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [API](#api)
- [Database](#database)
- [Evals](#evals)
- [Deployment](#deployment)

## Features

- **Answers in the same Gmail thread**, in the customer's language.
- **Uses only the knowledge base.** If the answer is not there, the email is escalated.
- **Escalates sensitive emails**, including refund requests, angry customers, safety issues, attachments and prompt injection attempts.
- **The model reports, Python decides.** Next steps for product problems, such as shipping a part or replacing a unit, come from plain code in [`app/ai/rules.py`](app/ai/rules.py).
- **Avoids mail loops** by skipping newsletters, no-reply senders and automatic replies.
- **Handles failures** by falling back to other models and trying a failed email up to 3 times.
- **Includes a dashboard** for events, tickets and knowledge base editing.

## How it works

### Architecture

```mermaid
flowchart LR
    Customer([Customer]) <-->|email| Gmail[Gmail inbox]
    Gmail <-->|Gmail API| Worker[Worker<br/>app.poller]
    Worker <-->|classify and write| Gemini[Gemini models]
    Worker <--> DB[(Postgres<br/>Supabase)]
    API[FastAPI<br/>app.main] <--> DB
    Dashboard[React dashboard] <-->|/api| API
    Team([Support team]) --> Dashboard
    Team -->|handles needs-human threads| Gmail
```

The worker checks the inbox every 60 seconds by default. **Check inbox now** in the dashboard runs the same check once, through the API.

### What happens to an email

```mermaid
flowchart TD
    A[New email] --> B{Automated, or thread<br/>already escalated?}
    B -->|yes| S[Skip]
    B -->|no| C[Classifier picks a section<br/>and drafts an acknowledgement]
    C --> D{Attachment, or<br/>needs a person?}
    D -->|yes| E[Escalate]
    D -->|no| F[Agent reads the knowledge base<br/>and drafts a reply]
    F --> G{Agent asks<br/>to escalate?}
    G -->|yes| E
    G -->|no| H{Product problem<br/>reported?}
    H -->|yes| I{Rules: can the customer<br/>do the next step?}
    I -->|no| E
    I -->|yes| K{Does the reply<br/>promise an action?}
    H -->|no| J{Enough information?}
    J -->|no| E
    J -->|yes| K
    K -->|yes| E
    K -->|no| R[Send the reply]
```

When an email is escalated, the customer gets a short acknowledgement and the message gets the `needs-human` label. The agent stays out of that thread until someone removes the label. Where the rules suggest a next step, the ticket shows it as the **proposed action**. A person carries it out.

Every handled message gets the `ai-processed` label, so it is not picked up again. Both labels are created automatically.

## Dashboard

*Screenshots use sample data.*

**Events** lists every email the agent picked up, with its status, number of attempts and any error.

![Events page](docs/images/events.png)

**Tickets** shows each conversation, its category and its proposed action (see the top of this page).

**Knowledge base** lets the team edit what the agent knows. Changes apply to the next email.

![Knowledge base editor](docs/images/knowledge-base.png)

## Tech stack

| Area | Tools |
| --- | --- |
| Backend | Python 3.13, FastAPI, Pydantic AI, psycopg |
| Models | Google Gemini |
| Email | Gmail API with OAuth |
| Database | Postgres on Supabase |
| Dashboard | React 19, TypeScript, Vite, Tailwind CSS, shadcn/ui |
| Deployment | Docker, GitHub Actions, Docker Hub, AWS EC2 and SSM |

## Project structure

```text
ai-customer-support/
├── .github/workflows/deploy.yml   # Build images and deploy to EC2
├── app/
│   ├── ai/
│   │   ├── classifier.py          # Picks a section, flags emails for a person
│   │   ├── agent.py               # Writes the reply using knowledge base tools
│   │   ├── decide.py              # Combines the AI steps into reply or escalate
│   │   ├── rules.py               # Next steps for product problems
│   │   └── schemas.py             # Structured model outputs
│   ├── config.py                  # Settings from environment variables
│   ├── db.py                      # Database queries
│   ├── gmail.py                   # Gmail client and message parsing
│   ├── guards.py                  # Emails the agent must not answer
│   ├── main.py                    # FastAPI app
│   ├── pipeline.py                # Handles one email from start to finish
│   └── poller.py                  # Worker loop
├── dashboard/                     # React dashboard
│   ├── src/
│   │   ├── components/            # Shared and shadcn/ui components
│   │   ├── lib/                   # API client and types
│   │   └── pages/                 # Login, events, tickets, knowledge base
│   ├── Dockerfile
│   └── nginx.conf
├── docs/images/                   # README screenshots
├── evals/                         # Test emails and the eval runner
├── knowledge_base/                # Markdown used to seed the database
├── playground/try_pipeline.py     # Try one question without sending email
├── scripts/
│   ├── get_refresh_token.py       # Gmail OAuth setup
│   ├── gmail_check.py             # Gmail test (sends a real reply)
│   └── seed_knowledge_base.py     # Load knowledge_base/ into the database
├── supabase/migrations/           # Database schema
├── docker-compose.yml
├── Dockerfile                     # API and worker image
├── pyproject.toml
└── uv.lock
```

## Getting started

### Prerequisites

- [uv](https://docs.astral.sh/uv/), which also installs Python 3.13 if needed
- Node.js 22 or later
- A Postgres database, such as a [Supabase](https://supabase.com) project
- A [Gemini API key](https://aistudio.google.com/apikey)
- A Google Cloud project with the Gmail API enabled and an OAuth client of type **Desktop app**

> [!WARNING]
> The worker replies to real emails in the connected inbox. Use a test Gmail account while you set things up.

### 1. Install

```bash
git clone https://github.com/Abhishek250996/ai-customer-support.git
cd ai-customer-support
uv sync
npm ci --prefix dashboard
```

### 2. Connect Gmail

Download the OAuth client file from Google Cloud, save it as `credentials.json` in the project root, then run:

```bash
uv run python scripts/get_refresh_token.py
```

Sign in with the support account. The script prints three values for the next step.

### 3. Create `.env`

Create a `.env` file in the project root:

```dotenv
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REFRESH_TOKEN=
GOOGLE_API_KEY=
DATABASE_URL=postgresql://user:password@host:5432/postgres
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD=choose-a-strong-password
```

Git ignores `.env`, `credentials.json` and `*.pem` files. Never commit them.

### 4. Set up the database

Run the SQL in [`supabase/migrations`](supabase/migrations) against your database, for example in the Supabase SQL editor. Then load the knowledge base:

```bash
uv run python -m scripts.seed_knowledge_base
```

Running the seed script again overwrites dashboard edits to entries with the same section and title.

### 5. Run

Use a separate terminal for each:

```bash
# API on http://localhost:8000
uv run uvicorn app.main:app --reload

# Dashboard on http://localhost:5173
npm run dev --prefix dashboard

# Worker: starts answering emails
uv run python -m app.poller
```

To see a decision without sending any email, edit the question in `playground/try_pipeline.py` and run:

```bash
uv run python playground/try_pipeline.py
```

## Configuration

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `GOOGLE_CLIENT_ID` | Yes | | Gmail OAuth client |
| `GOOGLE_CLIENT_SECRET` | Yes | | Gmail OAuth client |
| `GOOGLE_REFRESH_TOKEN` | Yes | | Access to the support inbox |
| `GOOGLE_API_KEY` | Yes | | Gemini API key |
| `DATABASE_URL` | Yes | | Postgres connection string |
| `DASHBOARD_PASSWORD` | For the dashboard | empty | Login is refused while this is empty |
| `DASHBOARD_USERNAME` | No | `admin` | Dashboard login |
| `CLASSIFIER_MODEL` | No | `google:gemini-3.5-flash-lite` | Sorts emails |
| `AGENT_MODEL` | No | `google:gemini-3.8-flash` | Writes replies |
| `FALLBACK_MODELS` | No | `google:gemini-3.5-flash-lite,google:gemini-3.1-flash-lite` | Tried in order when the main model fails |
| `MODEL_TIMEOUT_SECONDS` | No | `60` | Timeout for model requests |
| `POLL_INTERVAL_SECONDS` | No | `60` | Time between inbox checks |

## API

Every `/api` route uses HTTP Basic authentication with the dashboard login. Interactive docs are at `/docs`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check, no login needed |
| `GET` | `/api/login` | Check the login |
| `GET` | `/api/events` | Latest 100 events |
| `GET` | `/api/tickets` | Latest 100 tickets |
| `GET` | `/api/tickets/{ticket_id}/messages` | Messages in a ticket |
| `GET` | `/api/knowledge-base` | All knowledge base entries |
| `PUT` | `/api/knowledge-base/{entry_id}` | Update an entry's title and content |
| `POST` | `/api/poll` | Check the inbox now, which can send replies |

## Database

| Table | Contents |
| --- | --- |
| `events` | One row per Gmail message: status, attempts, error and decision |
| `tickets` | One row per Gmail thread: customer, category, status and proposed action |
| `messages` | Incoming and outgoing emails for each ticket |
| `knowledge_base` | Entries grouped by section |

## Evals

[`evals/golden_emails.py`](evals/golden_emails.py) holds 18 test emails, each with an expected section and action. They cover common questions, product problems, a German email and a prompt injection attempt.

```bash
uv run python -m evals.run_evals
```

The evals call Gemini and read the knowledge base from your database, but they do not send email. On a rate limit they wait a minute and retry, so a run can take a while.

## Deployment

```mermaid
flowchart LR
    Push[Push to main] --> Actions[GitHub Actions]
    Actions -->|build and push images| Hub[Docker Hub]
    Actions -->|OIDC role, SSM command| EC2[AWS EC2]
    Hub -->|docker compose pull| EC2
```

Every push to `main` runs [`deploy.yml`](.github/workflows/deploy.yml). It builds the API, worker and dashboard images, then restarts the API and dashboard on EC2. To push without deploying, add `[skip ci]` to the commit message.

### GitHub secrets

| Secret | Purpose |
| --- | --- |
| `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN` | Push images to Docker Hub |
| `AWS_ROLE_ARN` | Role that GitHub Actions assumes through OIDC |
| `EC2_INSTANCE_ID` | Server to deploy to |

### Server setup

1. Install Docker with the Compose plugin, and make sure the instance is managed by AWS Systems Manager.
2. Put `docker-compose.yml` and `.env` in `/home/ubuntu`. The workflow does not copy them.
3. Set up a reverse proxy with HTTPS. Both containers listen on localhost only, so send `/api` to `127.0.0.1:8000` and everything else to `127.0.0.1:5173`.

### Worker

The worker is in a separate Compose profile, and the workflow does not start or update it. Start it, or update it after a release, with:

```bash
sudo docker compose --profile worker pull worker
sudo docker compose --profile worker up -d worker
```

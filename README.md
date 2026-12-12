# ConceptBlocks
Turn beginner coding bugs into explainable, connected learning paths—from the tricky idea to a practice challenge and a project that uses it.

## Judges: start here
Read these sections for a quick evaluation:
1. [Run the app](#for-judges-run-the-app) to open the public, read-only sample without creating an account.
2. [How it uses Relate](#how-it-uses-relate) to review the graph model and a real query behind the bug tracer.
3. [API and data architecture](#api-and-data-architecture) to see how learner access and guardian consent are handled.
4. [Tools and AI use](#relate-and-third-party-tools) and [Prior work](#prior-work) for the technology and attribution disclosures.

Suggested walkthrough: trace the `= vs ==` bug to its concept, Pet Mood Meter, and Pet Mood Decision challenge, then check project readiness.

## Use case
New programmers often get stuck without knowing which earlier idea they need, or where that idea matters next. ConceptBlocks traces a mistake to its underlying concept, prerequisites, and unlocked ideas, then follows graph relationships to related projects and challenges. Learners can explore the map, check project readiness, practice with short challenges, and keep progress locally.

The graph makes those connections explicit: `Mistake -[:STEMS_FROM]-> Concept`, `Concept -[:PREREQUISITE_OF]-> Concept`, `Project -[:USES_CONCEPT {role}]-> Concept`, `Challenge -[:NEEDS_CONCEPT]-> Concept`, and `LearnerState -[:TRACKS]-> Concept`. For example, the `= vs ==` mistake connects through conditionals to the Pet Mood Meter project and its decision challenge.

## API and data architecture
- **FastAPI routers:** authentication, account/class management, and learning endpoints are separated under `conceptblocks/api/`; Pydantic request models validate inputs and dependencies enforce the signed-in account, role, learner ownership, and educator enrollment.
- **Account database:** SQLAlchemy 2.x models with Alembic migrations store adult accounts, password hashes, expiring sessions and email tokens, learner ownership, classes, and guardian-consented enrollments. SQLite is the local default; a MySQL URL can be supplied for a hosted single-instance deployment.
- **Learning graph:** Relate remains the graph store for concepts, projects, challenges, and their relationships. Learner progress remains attached to graph learner nodes, while the relational database is the source of truth for who may access each learner. Public graph snapshots omit learner nodes and learner progress.
- **Adult authentication:** guardians and educators register with an email and a 12-character-minimum password. Passwords use Argon2id hashes, sessions use opaque server-side tokens in HttpOnly cookies, mutating requests require a CSRF token, and verification/password-reset links are single-use and expire.
- **Guardian consent:** a guardian can enroll a learner using an educator's class code or accept an email invitation addressed to the guardian account. The guardian can revoke enrollment. Educators can only view learners currently enrolled in their classes; they cannot change learner progress.
- **Frontend:** Astro pages remain statically built and same-origin; their API client adds CSRF tokens and the branded account experience provides adult registration, login, verification, password reset, learner profiles, class enrollment, and account deletion.

## How it uses Relate
- **Mode: single file** — `data/conceptblocks.rl`.
- **Why this mode:** Relate runs in-process, without a database server or network dependency. A portable, persistent graph is practical for offline workshops, and committing the seeded file lets judges inspect the same starter graph after cloning.
- **What the graph models:** Concepts and prerequisite paths, projects and their core/stretch skills, common mistakes and the concepts they stem from or unlock, short challenges, and learner progress.
- **What Relate does in the app:** Cypher queries power the project readiness checker, concept recommendations, mistake diagnosis, challenge trails, and JSON graph snapshot. The bug tracer follows real graph paths to projects and challenges; it does not infer those links from page content.

For example, the bug tracer traverses from a mistake through its connected concept to projects that use that concept:

```cypher
MATCH (m:Mistake {id: $mistake_id})-[:STEMS_FROM]->(concept:Concept)
      <-[uses:USES_CONCEPT]-(project:Project)
RETURN DISTINCT project.id AS id, project.title AS title,
       uses.role AS role, concept.id AS concept_id
```

The web app is served by FastAPI with a built Astro frontend. The application UI assets are local; no remote database or third-party UI CDN is needed at runtime (the optional FastAPI Swagger docs load their styles and scripts from jsDelivr). Visitors can explore the seeded sample learner without signing in; this public demo is read-only. The concept map includes challenge nodes and supports zoom, pan, and reset controls. On narrow screens, the navigation collapses into a keyboard-accessible menu; the home page highlights challenge, map, and learning-trail actions.

Learner nicknames and progress use a pseudonymous graph ID, while the account database associates the nickname with its guardian. Educators only see the progress for learners whose guardian enrolled them into one of the educator's classes. Use nicknames only; do not enter sensitive personal details for children.

The public sample learner is available without an account so judges can explore the learning map, project trails, recommendations, and challenges immediately. Sample progress and challenge answers are not saved in demo mode. Adult sign-in is only needed to create private learner profiles and save progress.

The Graph Guide builds a deterministic, explainable path from a selected project to a concept and any connected practice challenge. It returns a small `conceptblocks.ui.v1` component surface inspired by agent-native UI patterns, but makes no AI or network call. This keeps the experience useful offline while leaving a future model/provider integration optional.

## Setup and run
Prerequisites: Python 3.10+, [uv](https://docs.astral.sh/uv/), and Node.js 22.23.4+ with npm 9.6.5+.

### For judges: run the app
The public sample is read-only and needs no account. Choose one of these ways to start it:

**Run the published container** (Docker; no source checkout or build required):

```bash
docker run --pull always --name conceptblocks --publish 127.0.0.1:8000:8000 --volume conceptblocks-data:/app/data ghcr.io/zeze1020/concept-blocks:latest
```

Open http://127.0.0.1:8000. The named volume keeps the graph and account database across restarts. Stop the container with `docker stop conceptblocks`; remove it with `docker rm conceptblocks`.

**Build and run from the source checkout** (Docker Engine and Compose plugin):

```bash
docker compose up --build
```

**Run directly from source** (Python, uv, Node.js, and npm): follow the setup commands below. This path is useful for development; Compose is the simpler source-based demo.

```bash
# Install the Python dependencies
uv sync

# Apply the account database schema
uv run alembic upgrade head

# Create or refresh the starter graph
uv run python seed.py

# Print real Relate query results in the terminal
uv run python app.py --demo

# Build the frontend
cd frontend
npm ci
npm run build
cd ..

# Launch the complete app at http://127.0.0.1:8000
uv run python app.py
```

### Run with Docker Compose
Docker Engine and the Compose plugin are required. The image builds the frontend and Python API, applies relational migrations on start, seeds the graph only if it is missing, runs as a non-root user, and keeps both data stores in a named volume.

```bash
docker compose up --build
# Open http://127.0.0.1:8000 (the demo is available without signing in)
```

In the default development configuration, account verification emails are printed in the app logs: `docker compose logs -f app`. Set `APP_ENV=production`, `PUBLIC_BASE_URL`, `ALLOWED_HOSTS`, and the SMTP environment variables before exposing a deployment to the internet; production startup rejects missing HTTPS, host allowlisting, or SMTP settings. See [Self-hosting configuration](#self-hosting-configuration).

The quick demo prints a sample project's mastered and missing concepts, next concept recommendations, a beginner-bug diagnosis, and the graph node/edge totals. The web app includes the zoomable Concept Map, local learner profiles, project readiness, challenge cards, the graph-guided learning path, grown-up insight views, and Bug Lab.

During frontend development, start the API with `uv run python app.py --api-only`, then run `cd frontend && npm run dev`; Astro proxies `/api` requests to the local API.

Run the graph tests with `uv run python -m unittest discover -s tests`. Check/build the frontend with `cd frontend && npm run check` or `npm run build`.

## Self-hosting configuration
The defaults bind only to `127.0.0.1`, use SQLite at `data/accounts.sqlite3`, and log account email messages to the API process for development. For a public single-instance deployment, terminate HTTPS at a trusted reverse proxy and set explicit allowed hosts, a public HTTPS URL, a durable database URL, and SMTP credentials:

```bash
export APP_ENV=production
export PUBLIC_BASE_URL=https://learn.example.org
export ALLOWED_HOSTS=learn.example.org
export DATABASE_URL='mysql+pymysql://conceptblocks:URL_ENCODED_PASSWORD@127.0.0.1/conceptblocks?charset=utf8mb4'
export SMTP_HOST=smtp.example.org
export SMTP_PORT=587
export SMTP_USERNAME=conceptblocks
export SMTP_PASSWORD='use-a-secret-manager'
export EMAIL_FROM='ConceptBlocks <noreply@example.org>'

uv run alembic upgrade head
uv run python app.py --host 127.0.0.1
```

Keep the relational database and `data/conceptblocks.rl` on durable storage, restrict access to the database and SMTP credentials, and take backups of both stores. `APP_ENV=production` requires HTTPS, an explicit host allowlist, and SMTP settings at startup. The current deployment model is a single API instance; SQLite is suitable for local use, while MySQL is preferable for concurrent hosted use. Before an internet-facing rollout, use a reverse proxy with request-size limits, TLS, backups, monitoring, and an operational security review; email verification and password reset do not replace abuse monitoring or a production email delivery setup.

## Where the data lives
The persistent Relate single-file graph is committed at [`data/conceptblocks.rl`](data/conceptblocks.rl). Run `uv run python seed.py` to initialize or refresh the sample graph before a demo. It includes the sample learner `kid_1` so the readiness and recommendation views have graph-backed progress immediately.

## Relate and third-party tools
- **Relate:** `relate-db` 1.5.0, single-file graph mode (`data/conceptblocks.rl`), Cypher queries for graph traversal and recommendations.
- **Other direct tools:** FastAPI, Pydantic, Uvicorn, SQLAlchemy, Alembic, SQLite/MySQL drivers, `pwdlib` with Argon2, Astro, Node.js/npm, and Docker Compose.
- **AI use:** no AI model, hosted AI service, or model-generated runtime feature is used. The Graph Guide is deterministic graph traversal.

## Prior work
The public repository was created on December 7, 2026, and its visible project commits begin December 8, within the Relate hackathon contest period. The GitHub history does not show earlier project commits. If any code or assets from outside this repository history were reused, disclose their source and license in the Devpost entry; only contest-period work is judged.

## Hackathon submission checklist
- [x] Public GitHub repository: https://github.com/ZEZE1020/concept-blocks
- [x] Required GitHub topic `relate`; recommended topic `relate-neo4j-hackathon` is also present.
- [x] Project title and overview are in this README.
- [x] Setup and Docker Compose instructions are documented.
- [x] Relate version, third-party tools, and AI use are stated above.
- [x] Public sample experience can be explored without login or payment.
- [ ] Confirm the Devpost entry is **submitted**, not draft; only one team member submits and lists teammates.
- [ ] Add a demo video (up to two minutes) or a public demo URL to the Devpost entry. The local Docker app is not a public hosted demo.
- [ ] Add a concise description to the GitHub repository About section (the repository description is currently blank).
- [ ] Disclose any prior code or assets not represented in this repository's visible commit history.

For a concise demo, trace the `= vs ==` bug to its connected concept, Pet Mood Meter, and the Pet Mood Decision challenge, then show project readiness. Record your own walkthrough and use only material you have permission to include.

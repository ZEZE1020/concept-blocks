# ConceptBlocks

ConceptBlocks helps kids connect coding ideas, playful projects, and beginner bugs—offline, with Scribby as their guide.

## Use case

Young learners often meet programming ideas in isolation and get stuck without knowing what to practice next. ConceptBlocks maps concepts to project needs and traces mistakes back to ideas they can learn. The important relationships are `PREREQUISITE_OF` (learning order), `USES_CONCEPT` (project skills), `STEMS_FROM` (the concept behind a bug), `UNLOCKS_CONCEPT` (what practice can unlock), and `TRACKS` (a learner's progress).

The web app includes an interactive concept map, project-readiness checks, short graph-backed challenges, a bug detective, and eight small concept lessons. Progress and challenge attempts are stored locally in the graph.

## How it uses Relate

**Mode: single file.** Relate stores the property graph in `data/conceptblocks.rl`, using the `.rl` single-file format supported by `relate-db` 1.5.0. Queries run in-process through Relate's Python API; no external database server is needed. Single-file mode was chosen for offline workshops, portable learner progress, and reproducible judging: install the Python dependencies, run the seed script, and the same graph is ready to explore.

The graph models eight programming concepts, three mini-projects, five common mistakes, three challenges, and learner progress. Relationships connect prerequisites, projects to their required ideas, mistakes to their source and unlocked concepts, challenges to concepts, and learners to progress and completed challenges.

## Setup and run

Requires Python 3.10+, `uv`, Node.js 22.23.4+, and npm 9.6.5+ (npm 10 is used in the commands below).

```bash
# Install Python dependencies and create the graph
uv sync
uv run python seed.py

# Install frontend dependencies and build the offline-ready Astro site
cd frontend
npx --yes npm@10 install
npx --yes npm@10 run build
cd ..

# Run the local web app (API and built frontend)
uv run python app.py
```

Open <http://127.0.0.1:8000>. Once dependencies and the frontend build are present, the app itself uses only local assets and the embedded Relate graph.

Print sample graph query results without starting the web server:

```bash
uv run python app.py --demo
```

For frontend development, run the API in one terminal and Astro in another. Astro proxies `/api` requests to the local Python server:

```bash
# Terminal 1, from the project root
uv run python app.py --api-only

# Terminal 2
cd frontend
npx --yes npm@10 run dev
```

Run the backend tests with:

```bash
uv run python -m unittest discover -s tests
```

The production frontend is a static Astro build served by FastAPI alongside the Relate-backed API. For a trusted private network, the server can bind to another interface with `uv run python app.py --host 0.0.0.0`; this single-user learning app does not include authentication or TLS, so do not expose it directly to the public internet.

## Where the data lives

The persistent Relate single-file graph is stored at `data/conceptblocks.rl`. Running `uv run python seed.py` creates or refreshes the seeded graph. Learner progress remains in that file.

## Product structure

- `frontend/src/pages/` contains the routed Astro experience; `frontend/src/content/lessons/` contains Markdown lessons validated by a content schema.
- `frontend/src/components/`, `frontend/src/styles/`, and `frontend/src/scripts/` keep the shared shell, styles, and page interactions modular.
- `frontend/public/icons/` bundles the Icons8 art and Scribby image locally. The footer links to [Icons8](https://icons8.com) for attribution; Scribby's selected image is available from [Icons8](https://img.icons8.com/?size=100&id=DWNklAs2PRnu&format=png&color=000000).
- `app.py` provides the FastAPI routes and serves `frontend/dist/`; `graph_engine.py` contains Relate queries and tutor logic; `seed.py` makes the graph reproducible.

Challenge and coach cards use the versioned `conceptblocks.ui.v1` component schema. The browser only renders a fixed component allow-list and escapes graph text; it never executes generated HTML or JavaScript. This is an A2UI-inspired foundation for future local/agent-driven cards, not an implementation of Google's A2UI protocol or a dependency on an online model.

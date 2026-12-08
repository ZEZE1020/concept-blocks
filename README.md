# ConceptBlocks
Turn beginner coding bugs into explainable, connected learning paths—from the tricky idea to a practice challenge and a project that uses it.

## Use case
New programmers often get stuck without knowing which earlier idea they need, or where that idea matters next. ConceptBlocks traces a mistake to its underlying concept, prerequisites, and unlocked ideas, then follows graph relationships to related projects and challenges. Learners can explore the map, check project readiness, practice with short challenges, and keep progress locally.

The graph makes those connections explicit: `Mistake -[:STEMS_FROM]-> Concept`, `Concept -[:PREREQUISITE_OF]-> Concept`, `Project -[:USES_CONCEPT {role}]-> Concept`, `Challenge -[:NEEDS_CONCEPT]-> Concept`, and `LearnerState -[:TRACKS]-> Concept`. For example, the `= vs ==` mistake connects through conditionals to the Pet Mood Meter project and its decision challenge.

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

The web app is served locally by FastAPI with a built Astro frontend. Its UI assets are local; no CDN or remote database is needed at runtime.

## Setup and run
Prerequisites: Python 3.10+, [uv](https://docs.astral.sh/uv/), and Node.js 22.23.4+ with npm 9.6.5+.

```bash
# Install the Python dependencies
uv sync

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

The quick demo prints a sample project's mastered and missing concepts, next concept recommendations, a beginner-bug diagnosis, and the graph node/edge totals. The web app includes the Concept Map, project readiness, challenge cards, and Bug Lab. The Bug Lab shows the relationship path and clickable project/challenge links.

During frontend development, start the API with `uv run python app.py --api-only`, then run `cd frontend && npm run dev`; Astro proxies `/api` requests to the local API.

Run the graph tests with `uv run python -m unittest discover -s tests`. Check/build the frontend with `cd frontend && npm run check` or `npm run build`.

## Where the data lives
The persistent Relate single-file graph is committed at [`data/conceptblocks.rl`](data/conceptblocks.rl). Run `uv run python seed.py` to initialize or refresh the sample graph before a demo. It includes the sample learner `kid_1` so the readiness and recommendation views have graph-backed progress immediately.

## Hackathon submission
The public repository is tagged with the required GitHub topic `relate` and the recommended `relate-neo4j-hackathon`. For a concise demo, trace the `= vs ==` bug to its connected concept, Pet Mood Meter, and the Pet Mood Decision challenge, then show project readiness. Attach the 1–2 minute walkthrough video to the Devpost submission.

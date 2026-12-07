import {api, escapeHtml, icon, showError} from "./api.js";
import {iconForConcept, iconForProject} from "./icons.js";

const layers = {
  learning: new Set(["PREREQUISITE_OF"]),
  projects: new Set(["USES_CONCEPT"]),
  bugs: new Set(["STEMS_FROM", "UNLOCKS_CONCEPT"]),
  all: new Set(["PREREQUISITE_OF", "USES_CONCEPT", "STEMS_FROM", "UNLOCKS_CONCEPT"])
};
const colors = {Concept: "#dff5f1", Project: "#fff2bd", Mistake: "#ffe5df"};
const labels = {
  PREREQUISITE_OF: "learn first",
  USES_CONCEPT: "used in",
  STEMS_FROM: "idea behind",
  UNLOCKS_CONCEPT: "can unlock"
};
let snapshot;
let selectedId;
let activeLayer = "learning";

function nodeIcon(node) {
  if (node.labels.includes("Concept")) return iconForConcept(node.properties.id);
  if (node.labels.includes("Project")) return iconForProject(node.properties.id);
  return "bug";
}

function nodeTitle(node) {
  return node.properties.name || node.properties.title || node.properties.pattern || "Block";
}

function position(node, index) {
  if (node.labels.includes("Project")) return {x: 190 + index * 400, y: 112};
  if (node.labels.includes("Concept")) return {x: 150 + (index % 4) * 300, y: index < 4 ? 315 : 510};
  return {x: 120 + index * 240, y: 690};
}

function pathBetween(from, to) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const scale = 1 / Math.max(Math.abs(dx) / 100, Math.abs(dy) / 40);
  const x1 = from.x + dx * scale;
  const y1 = from.y + dy * scale;
  const x2 = to.x - dx * scale;
  const y2 = to.y - dy * scale;
  const bend = Math.max(-35, Math.min(35, dx * .06));
  return {
    d: `M${x1},${y1} Q${(x1+x2)/2+bend},${(y1+y2)/2} ${x2},${y2}`,
    x: (x1+x2)/2+bend,
    y: (y1+y2)/2
  };
}

export async function initMap(graph) {
  snapshot = graph;
  document.querySelectorAll("[data-layer]").forEach((button) => {
    button.addEventListener("click", () => {
      activeLayer = button.dataset.layer;
      document.querySelectorAll("[data-layer]").forEach((item) =>
        item.setAttribute("aria-pressed", String(item === button)));
      draw();
    });
  });
  document.querySelector("#map-search").addEventListener("input", draw);
  draw();
}

export function selectConceptById(conceptId) {
  return selectNode(conceptId);
}

function draw() {
  const svg = document.querySelector("#graph");
  const nodes = snapshot.nodes.filter((node) =>
    ["Concept", "Project", "Mistake"].includes(node.labels[0]));
  const ordered = [...nodes].sort((a, b) => {
    const rank = {Project: 0, Concept: 1, Mistake: 2};
    return rank[a.labels[0]] - rank[b.labels[0]] || nodeTitle(a).localeCompare(nodeTitle(b));
  });
  const counters = {Project: 0, Concept: 0, Mistake: 0};
  const positions = new Map();
  const statusByConcept = new Map();
  const learnerStates = new Map(snapshot.nodes.filter((node) => node.labels.includes("LearnerState"))
    .map((node) => [node.properties.concept_id, node.properties.status]));
  snapshot.edges.filter((edge) => edge.type === "TRACKS").forEach((edge) => {
    const state = snapshot.nodes.find((node) => node.element_id === edge.source);
    const concept = snapshot.nodes.find((node) => node.element_id === edge.target);
    if (state?.properties.kid_id === "kid_1" && concept) {
      statusByConcept.set(concept.properties.id, state.properties.status);
    }
  });
  learnerStates.forEach((status, id) => statusByConcept.set(id, status));
  ordered.forEach((node) => positions.set(node.element_id, position(node, counters[node.labels[0]]++)));
  const selectedNode = ordered.find((node) => node.properties.id === selectedId);
  const query = document.querySelector("#map-search").value.trim().toLocaleLowerCase();
  const visibleEdges = snapshot.edges.filter((edge) => {
    if (!layers[activeLayer].has(edge.type)) return false;
    return !selectedNode || edge.source === selectedNode.element_id || edge.target === selectedNode.element_id;
  });

  const edgeMarkup = visibleEdges.map((edge) => {
    const from = positions.get(edge.source), to = positions.get(edge.target);
    if (!from || !to) return "";
    const line = pathBetween(from, to);
    const label = selectedNode
      ? `<text class="edge-label" x="${line.x}" y="${line.y-6}">${escapeHtml(labels[edge.type])}</text>`
      : "";
    return `<g><path class="edge" d="${line.d}"></path>${label}</g>`;
  }).join("");

  const nodeMarkup = ordered.map((node) => {
    const point = positions.get(node.element_id);
    const kind = node.labels[0];
    const title = nodeTitle(node);
    const id = node.properties.id;
    const status = kind === "Concept" ? (statusByConcept.get(id) || "unseen") : kind;
    const matches = !query || `${title} ${node.properties.summary || node.properties.theme || ""}`.toLocaleLowerCase().includes(query);
    const selected = id === selectedId;
    return `<g class="graph-node${selected ? " selected" : ""}${matches ? "" : " dimmed"}" tabindex="0" role="button"
      aria-pressed="${selected}" aria-label="${escapeHtml(`${kind}: ${title}`)}" data-node-id="${escapeHtml(id)}">
      <rect x="${point.x-100}" y="${point.y-40}" width="200" height="80" fill="${colors[kind] || "#edf3f5"}"></rect>
      <image href="/icons/${nodeIcon(node)}.png" x="${point.x-78}" y="${point.y-14}" width="28" height="28"></image>
      <text class="node-title" x="${point.x+14}" y="${point.y-3}" text-anchor="middle">${escapeHtml(title.length > 23 ? `${title.slice(0, 21)}…` : title)}</text>
      <text class="node-subtitle" x="${point.x+14}" y="${point.y+18}" text-anchor="middle">${escapeHtml(status)}</text>
    </g>`;
  }).join("");

  svg.innerHTML = `<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L0,6 L7,3 z" fill="#087c79"></path></marker></defs>${edgeMarkup}${nodeMarkup}`;
  svg.querySelectorAll(".graph-node").forEach((element) => {
    const activate = () => selectNode(element.dataset.nodeId);
    element.addEventListener("click", activate);
    element.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); activate(); }
    });
  });
}

async function selectNode(id) {
  selectedId = id;
  draw();
  const node = snapshot.nodes.find((item) => item.properties.id === id);
  if (!node) return;
  if (node.labels.includes("Concept")) {
    const target = document.querySelector("#concept-detail");
    target.innerHTML = '<p class="loading-note">Following the idea trail…</p>';
    try {
      const data = await api(`/api/concept?concept_id=${encodeURIComponent(id)}`);
      renderConcept(data);
    } catch (error) { showError(target, error); }
  } else if (node.labels.includes("Project")) {
    window.location.href = `/projects/?project=${encodeURIComponent(id)}`;
  } else {
    window.location.href = `/bug-lab/?mistake=${encodeURIComponent(id)}`;
  }
}

function chips(items, key = "name") {
  return items.length
    ? `<div class="concept-chips">${items.map((item) => `<span class="concept-chip">${escapeHtml(item[key])}${item.role ? ` · ${escapeHtml(item.role)}` : ""}</span>`).join("")}</div>`
    : '<p class="empty-note">No connected blocks yet.</p>';
}

function renderConcept({concept, prerequisites, next_concepts, projects, mistakes}) {
  const target = document.querySelector("#concept-detail");
  const mastered = concept.status === "mastered";
  target.innerHTML = `${icon("brain", "detail-illustration")}<p class="eyebrow">${escapeHtml(concept.age_band)} · ${escapeHtml(concept.status)}</p>
    <h2>${escapeHtml(concept.name)}</h2><p>${escapeHtml(concept.summary)}</p>
    <div class="hint-card">💡 ${escapeHtml(concept.kid_analogy)}</div>
    <h3 class="detail-label">Learn first</h3>${chips(prerequisites)}
    <h3 class="detail-label">Unlocks next</h3>${chips(next_concepts)}
    <h3 class="detail-label">Used in projects</h3>${chips(projects, "title")}
    <h3 class="detail-label">Bug clues</h3>${chips(mistakes, "pattern")}
    <p><a class="text-action" href="/lessons/${escapeHtml(concept.id)}/">Open the mini lesson →</a></p>
    <div class="detail-actions"><button class="button button-primary" data-progress="learning" data-concept="${escapeHtml(concept.id)}">Practice</button>
    <button class="button button-gold" data-progress="mastered" data-concept="${escapeHtml(concept.id)}"${mastered ? " disabled" : ""}>${mastered ? "Mastered" : "I got it!"}</button>
    <button class="text-action" data-progress="stuck" data-concept="${escapeHtml(concept.id)}">I'm stuck</button></div>`;
  target.querySelectorAll("[data-progress]").forEach((button) => button.addEventListener("click", async () => {
    try {
      await api("/api/progress", {
        method: "PUT",
        body: JSON.stringify({kid_id: "kid_1", concept_id: button.dataset.concept, status: button.dataset.progress})
      });
      snapshot = await api("/api/snapshot");
      draw();
      const updated = await api(`/api/concept?concept_id=${encodeURIComponent(button.dataset.concept)}`);
      renderConcept(updated);
      window.dispatchEvent(new CustomEvent("conceptblocks:refresh"));
    } catch (error) { showError(target, error); }
  }));
}

import {api, escapeHtml, getActiveLearnerId, icon, showError} from "./api.js";
import {iconForProject} from "./icons.js";

let projects = [];
let selectedProjectId;

export async function initProjects(snapshot) {
  projects = snapshot.nodes
    .filter((node) => node.labels.includes("Project"))
    .map((node) => node.properties);
  const grid = document.querySelector("#project-grid");
  grid.innerHTML = projects.map((project) => `
    <button class="project-card" type="button" aria-pressed="false" data-project-id="${escapeHtml(project.id)}">
      ${icon(iconForProject(project.id), "project-icon")}
      <span class="card-tag">${escapeHtml(project.difficulty)}</span>
      <strong>${escapeHtml(project.title)}</strong><p>${escapeHtml(project.theme)}</p>
    </button>`).join("");
  grid.querySelectorAll("[data-project-id]").forEach((card) =>
    card.addEventListener("click", () => selectProject(card.dataset.projectId)));
}

export async function selectProject(projectId) {
  selectedProjectId = projectId;
  document.querySelectorAll("[data-project-id]").forEach((card) =>
    card.setAttribute("aria-pressed", String(card.dataset.projectId === projectId)));
  const target = document.querySelector("#readiness-result");
  target.innerHTML = '<p class="loading-note">Following the project’s concept links…</p>';
  try {
    const kidId = encodeURIComponent(getActiveLearnerId());
    const data = await api(`/api/readiness?kid_id=${kidId}&project_id=${encodeURIComponent(projectId)}`);
    const percent = data.required.length
      ? Math.round((data.mastered.length / data.required.length) * 100)
      : 0;
    target.innerHTML = `<div class="readiness-banner ${data.ready ? "ready" : "not-ready"}">
      <span aria-hidden="true">${data.ready ? "✦" : "↗"}</span>
      <span>${data.ready ? "You’re ready for this mission!" : `Your trail is ${percent}% explored. Keep going!`}</span>
    </div>
    <progress class="progress-track" aria-label="Project concept progress" value="${percent}" max="100">${percent}%</progress>
    <div class="readiness-columns">
      <section><h3>Ready ideas</h3>${renderConceptList(data.mastered, "Your mastered ideas appear here.")}</section>
      <section><h3>Still exploring</h3>${renderConceptList(data.missing, "No missing concepts. Let’s build!")}</section>
      <section><h3>Unlocked next</h3>${renderChips(data.unlocked_next)}</section>
    </div>`;
  } catch (error) {
    showError(target, error);
  }
}

function renderConceptList(items, empty) {
  return items.length
    ? `<ul class="concept-list">${items.map((item) => `<li><strong>${escapeHtml(item.name)}</strong><small>${escapeHtml(item.status)} · ${item.attempts} tries</small></li>`).join("")}</ul>`
    : `<p class="empty-note">${escapeHtml(empty)}</p>`;
}

function renderChips(items) {
  return items.length
    ? `<div class="concept-chips">${items.map((item) => `<span class="concept-chip">${escapeHtml(item.name)}</span>`).join("")}</div>`
    : '<p class="empty-note">Practice a prerequisite to unlock another idea.</p>';
}

export function selectedProject() {
  return selectedProjectId;
}

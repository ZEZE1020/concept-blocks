import {
  api,
  escapeHtml,
  getActiveLearnerId,
  showError
} from "./api.js";

function renderStatusCounts(counts) {
  const labels = [
    ["mastered", "Mastered ideas"],
    ["learning", "Learning"],
    ["stuck", "Could use support"],
    ["unseen", "Not started"]
  ];
  return `<div class="insight-grid">${labels.map(([key, label]) => `
    <article class="insight-card"><strong>${counts[key]}</strong><span>${label}</span></article>
  `).join("")}</div>`;
}

function renderParentInsights(insights) {
  const summary = document.querySelector("#parent-summary");
  summary.innerHTML = `<p class="muted">A snapshot for <strong>${escapeHtml(insights.learner.display_name)}</strong>—progress is a guide, not a grade.</p>
    ${renderStatusCounts(insights.status_counts)}
    <h3 class="detail-label">Gentle next steps</h3>
    ${insights.recommendations.length
      ? `<ul class="insight-list">${insights.recommendations.slice(0, 3).map((concept) =>
        `<li><strong>${escapeHtml(concept.name)}</strong> · ${escapeHtml(concept.summary)}</li>`
      ).join("")}</ul>`
      : '<p class="empty-note">Choose a lesson, project, or challenge to keep exploring.</p>'}`;

  const stuck = document.querySelector("#parent-stuck");
  stuck.innerHTML = insights.stuck_concepts.length
    ? `<ul class="insight-list">${insights.stuck_concepts.map((concept) =>
      `<li><strong>${escapeHtml(concept.name)}</strong> · ${escapeHtml(concept.kid_analogy)}</li>`
    ).join("")}</ul>`
    : '<p class="empty-note">No ideas are marked stuck. Keep celebrating the questions.</p>';

  document.querySelector("#parent-projects").innerHTML =
    `<div class="profile-grid">${insights.projects.map(({project, readiness}) => {
      const percent = readiness.required.length
        ? Math.round(readiness.mastered.length / readiness.required.length * 100)
        : 0;
      return `<article class="profile-summary">
        <strong>${escapeHtml(project.title)}</strong>
        <span>${percent}% of its idea trail mastered · ${readiness.missing.length} still exploring</span>
        <a href="/projects/?project=${encodeURIComponent(project.id)}">Open readiness trail →</a>
      </article>`;
    }).join("")}</div>`;
}

function renderTeacherProfiles(profiles) {
  const target = document.querySelector("#teacher-learners");
  target.innerHTML = profiles.length
    ? `<div class="profile-grid">${profiles.map((profile) => `
      <article class="profile-summary">
        <strong>${escapeHtml(profile.display_name)}</strong>
        <span>${profile.mastered} mastered · ${profile.stuck} could use support</span>
        <span>${profile.attempts} total tries · ${profile.completed_challenges} missions completed</span>
        <a href="/explore/">Open the concept map →</a>
      </article>
    `).join("")}</div>`
    : '<p class="empty-note">No local profiles found.</p>';
}

function renderGraphOverview(snapshot) {
  const nodeCounts = new Map();
  const edgeCounts = new Map();
  snapshot.nodes.forEach((node) => {
    const label = node.labels[0] || "Unlabeled";
    nodeCounts.set(label, (nodeCounts.get(label) || 0) + 1);
  });
  snapshot.edges.forEach((edge) => {
    edgeCounts.set(edge.type, (edgeCounts.get(edge.type) || 0) + 1);
  });
  const groups = [
    ...[...nodeCounts].map(([label, count]) => [`${label} nodes`, count]),
    ...[...edgeCounts].map(([label, count]) => [`${label} links`, count])
  ];
  document.querySelector("#admin-graph").innerHTML =
    `<div class="graph-count-grid">${groups.map(([label, count]) =>
      `<article class="graph-count"><strong>${count}</strong><span>${escapeHtml(label)}</span></article>`
    ).join("")}</div>`;
}

function initRoleTabs() {
  const tabs = document.querySelectorAll("[data-role]");
  const panels = document.querySelectorAll("[data-role-panel]");
  tabs.forEach((tab) => tab.addEventListener("click", () => {
    tabs.forEach((item) => item.setAttribute("aria-selected", String(item === tab)));
    panels.forEach((panel) => { panel.hidden = panel.dataset.rolePanel !== tab.dataset.role; });
  }));
}

async function initGrownUps() {
  initRoleTabs();
  const kidId = encodeURIComponent(getActiveLearnerId());
  try {
    const [insights, {learners}, snapshot] = await Promise.all([
      api(`/api/learner-insights?kid_id=${kidId}`),
      api("/api/learners"),
      api("/api/snapshot")
    ]);
    renderParentInsights(insights);
    renderTeacherProfiles(learners);
    renderGraphOverview(snapshot);
  } catch (error) {
    showError(document.querySelector("#parent-summary"), error);
    showError(document.querySelector("#teacher-learners"), error);
    showError(document.querySelector("#admin-graph"), error);
  }
}

initGrownUps();

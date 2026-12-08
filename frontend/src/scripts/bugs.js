import {api, escapeHtml, icon, showError} from "./api.js";

export async function initBugLab() {
  const target = document.querySelector("#diagnosis-result");
  const [snapshot] = await Promise.all([api("/api/snapshot")]);
  const mistakes = snapshot.nodes.filter((node) => node.labels.includes("Mistake"));
  document.querySelector("#mistake-select").innerHTML = mistakes.map((node) =>
    `<option value="${escapeHtml(node.properties.id)}">${escapeHtml(node.properties.pattern)}</option>`
  ).join("");

  document.querySelector("#bug-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    await diagnose();
  });
  document.querySelectorAll("[data-scenario]").forEach((button) =>
    button.addEventListener("click", () => {
      document.querySelector("#scenario-input").value = button.dataset.scenario;
      diagnose();
    }));

  async function diagnose(mistakeId) {
    target.innerHTML = '<p class="loading-note">Following the clue through the idea graph…</p>';
    try {
      const scenario = document.querySelector("#scenario-input").value.trim();
      const id = mistakeId || document.querySelector("#mistake-select").value;
      const data = scenario
        ? await api("/api/diagnose", {method: "POST", body: JSON.stringify({scenario})})
        : await api(`/api/diagnose?mistake_id=${encodeURIComponent(id)}`);
      const projectPaths = data.connected_projects.length
        ? data.connected_projects.map((project) => `
          <a class="context-path" href="/projects/?project=${encodeURIComponent(project.id)}">
            <strong>${escapeHtml(project.title)}</strong>
            <span>Through ${escapeHtml(project.concept_name)} · ${escapeHtml(project.role)}</span>
          </a>`).join("")
        : '<p class="empty-note">No seeded project uses this idea yet.</p>';
      const challengePaths = data.connected_challenges.length
        ? data.connected_challenges.map((challenge) => `
          <a class="context-path" href="/challenges/?challenge=${encodeURIComponent(challenge.id)}">
            <strong>${escapeHtml(challenge.title)}</strong>
            <span>Through ${escapeHtml(challenge.concept_name)} · ${escapeHtml(challenge.difficulty)}</span>
          </a>`).join("")
        : '<p class="empty-note">No seeded challenge practices this idea yet.</p>';
      target.innerHTML = `${icon("bug", "detail-illustration")}<p class="eyebrow">Mystery traced</p>
        <h2>${escapeHtml(data.mistake.pattern)}</h2>
        <div class="diagnosis-result">
          <article class="diagnosis-card clue"><h3>The clue</h3><p>${escapeHtml(data.mistake.kid_explanation)}</p></article>
          <article class="diagnosis-card"><h3>Connected idea</h3><p><strong>${data.stems_from.map((concept) => escapeHtml(concept.name)).join(", ")}</strong></p><p>${escapeHtml(data.kid_analogy)}</p>
            ${data.prerequisites.length ? `<p>Helpful earlier steps: ${data.prerequisites.map((concept) => escapeHtml(concept.name)).join(" → ")}</p>` : ""}
          </article>
          <article class="diagnosis-card hint"><h3>A gentle hint</h3><p>${escapeHtml(data.hint)}</p></article>
          <article class="diagnosis-card"><h3>Ideas this can unlock</h3><div class="concept-chips">${data.unlocks.map((concept) => `<span class="concept-chip">${escapeHtml(concept.name)}</span>`).join("")}</div></article>
          <article class="diagnosis-card graph-evidence">
            <h3>Connected context from Relate</h3>
            <p class="graph-query">Mistake -[STEMS_FROM]-> Concept <-[USES_CONCEPT]- Project</p>
            <div class="context-path-list">${projectPaths}</div>
            <p class="graph-query">Mistake -[STEMS_FROM]-> Concept <-[NEEDS_CONCEPT]- Challenge</p>
            <div class="context-path-list">${challengePaths}</div>
          </article>
        </div>`;
    } catch (error) {
      showError(target, error);
    }
  }

  return {
    selectMistake(mistakeId) {
      document.querySelector("#scenario-input").value = "";
      document.querySelector("#mistake-select").value = mistakeId;
      diagnose(mistakeId);
    }
  };
}

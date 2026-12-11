import {api, escapeHtml, getActiveLearnerId, showError} from "./api.js";
import {renderSurface} from "./ui-renderer.js";

async function initGuide() {
  const form = document.querySelector("#guide-form");
  const projectSelect = document.querySelector("#guide-project");
  const target = document.querySelector("#guide-surface");
  try {
    const graph = await api("/api/snapshot");
    const projects = graph.nodes
      .filter((node) => node.labels.includes("Project"))
      .map((node) => node.properties)
      .sort((left, right) => left.title.localeCompare(right.title));
    if (!projects.length) throw new Error("No project goals are available in this graph.");

    projectSelect.innerHTML = projects.map((project) =>
      `<option value="${escapeHtml(project.id)}">${escapeHtml(project.title)}</option>`
    ).join("");
    const requestedProject = new URLSearchParams(window.location.search).get("project");
    if (projects.some((project) => project.id === requestedProject)) {
      projectSelect.value = requestedProject;
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      target.innerHTML = '<p class="loading-note">Following your progress through the graph…</p>';
      try {
        const kidId = encodeURIComponent(getActiveLearnerId());
        const projectId = encodeURIComponent(projectSelect.value);
        const surface = await api(
          `/api/learning-guide?kid_id=${kidId}&project_id=${projectId}`
        );
        target.innerHTML = renderSurface(surface);
      } catch (error) {
        showError(target, error);
      }
    });
  } catch (error) {
    showError(target, error);
  }
}

initGuide();

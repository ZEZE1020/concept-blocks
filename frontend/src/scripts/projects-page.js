import {api, showError} from "./api.js";
import {initProjects, selectProject} from "./projects.js";

async function startProjects() {
  const grid = document.querySelector("#project-grid");
  try {
    const graph = await api("/api/snapshot");
    await initProjects(graph);
    const projectId = new URLSearchParams(window.location.search).get("project");
    if (projectId) await selectProject(projectId);
  } catch (error) {
    showError(grid, error);
  }
}

startProjects();

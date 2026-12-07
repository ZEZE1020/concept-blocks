import {api, showError} from "./api.js";
import {initMap, selectConceptById} from "./map.js";

async function startExplore() {
  const detail = document.querySelector("#concept-detail");
  try {
    const graph = await api("/api/snapshot");
    await initMap(graph);
    const conceptId = new URLSearchParams(window.location.search).get("concept");
    if (conceptId) await selectConceptById(conceptId);
  } catch (error) {
    showError(detail, error);
  }
}

startExplore();

import {api, getActiveLearnerId, showError} from "./api.js";
import {loadCoach} from "./coach.js";

async function loadHome() {
  try {
    const kidId = encodeURIComponent(getActiveLearnerId());
    const [graph, {recommendations}, {challenges}] = await Promise.all([
      api("/api/snapshot"),
      api(`/api/recommendations?kid_id=${kidId}`),
      api(`/api/challenges?kid_id=${kidId}`)
    ]);
    const concepts = graph.nodes.filter((node) => node.labels.includes("Concept"));
    const mastered = graph.nodes.filter((node) =>
      node.labels.includes("LearnerState") &&
      node.properties.kid_id === getActiveLearnerId() &&
      node.properties.status === "mastered"
    ).length;
    document.querySelector("#mastery-count").textContent = `${mastered} / ${concepts.length}`;
    document.querySelector("#next-count").textContent = String(recommendations.length);
    document.querySelector("#challenge-count").textContent =
      `${challenges.filter((challenge) => challenge.completed).length} / ${challenges.length}`;
    await loadCoach();
  } catch (error) {
    showError(document.querySelector("#coach-surface"), error);
  }
}

loadHome();

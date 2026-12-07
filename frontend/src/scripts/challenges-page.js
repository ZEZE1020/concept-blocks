import {showError} from "./api.js";
import {initChallenges, openChallenge, refreshChallenges} from "./challenges.js";

async function startChallenges() {
  const grid = document.querySelector("#challenge-grid");
  try {
    await initChallenges();
    await refreshChallenges();
    const challengeId = new URLSearchParams(window.location.search).get("challenge");
    if (challengeId) {
      await openChallenge(challengeId);
    }
  } catch (error) {
    showError(grid, error);
  }
}

startChallenges();

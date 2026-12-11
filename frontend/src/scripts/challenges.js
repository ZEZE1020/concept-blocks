import {api, escapeHtml, getActiveLearnerId, icon, showError} from "./api.js";
import {renderSurface} from "./ui-renderer.js";

let challengeCards = [];
let selectedChallengeId;

export async function initChallenges() {
  document.querySelector("#challenge-grid").addEventListener("click", async (event) => {
    const card = event.target.closest("[data-challenge-id]");
    if (card) await openChallenge(card.dataset.challengeId);
  });
  document.querySelector("#challenge-surface").addEventListener("click", async (event) => {
    const answer = event.target.closest("[data-answer-id]");
    if (answer) await submitAnswer(answer.dataset.answerId);
  });
}

export async function refreshChallenges(challenges = null) {
  if (!challenges) {
    const kidId = encodeURIComponent(getActiveLearnerId());
    const result = await api(`/api/challenges?kid_id=${kidId}`);
    challenges = result.challenges;
  }
  challengeCards = challenges;
  const grid = document.querySelector("#challenge-grid");
  grid.innerHTML = challengeCards.map((challenge) => `
    <button class="challenge-card" type="button" aria-pressed="${challenge.id === selectedChallengeId}" data-challenge-id="${escapeHtml(challenge.id)}">
      ${icon(challenge.completed ? "trophy" : "target", "challenge-card-icon")}
      <span class="card-tag">${escapeHtml(challenge.difficulty)}</span>
      <strong>${escapeHtml(challenge.title)}</strong><p>${escapeHtml(challenge.story)}</p>
      ${challenge.completed ? '<span class="card-complete">Mission complete</span>' : ""}
    </button>`).join("");
  const challengeCount = document.querySelector("#challenge-count");
  if (challengeCount) {
    challengeCount.textContent =
      `${challengeCards.filter((challenge) => challenge.completed).length} / ${challengeCards.length}`;
  }
}

export async function openChallenge(challengeId) {
  selectedChallengeId = challengeId;
  document.querySelectorAll("[data-challenge-id]").forEach((card) =>
    card.setAttribute("aria-pressed", String(card.dataset.challengeId === challengeId)));
  const target = document.querySelector("#challenge-surface");
  target.innerHTML = '<p class="loading-note">Opening the mission card…</p>';
  try {
    const kidId = encodeURIComponent(getActiveLearnerId());
    const surface = await api(`/api/challenge?challenge_id=${encodeURIComponent(challengeId)}&kid_id=${kidId}`);
    target.innerHTML = renderSurface(surface);
    if (document.documentElement.dataset.demoMode === "true") {
      target.querySelectorAll("[data-answer-id]").forEach((button) => { button.disabled = true; });
      target.insertAdjacentHTML("beforeend", '<p class="demo-readonly-note">You’re exploring the read-only demo. <a href="/account/">Sign in</a> to save challenge attempts.</p>');
    }
    if (surface.challenge.completed) {
      target.insertAdjacentHTML("beforeend", '<div class="challenge-feedback good">This mission is already in your explorer log.</div>');
    }
  } catch (error) {
    showError(target, error);
  }
}

async function submitAnswer(answerId) {
  const target = document.querySelector("#challenge-surface");
  const buttons = target.querySelectorAll("[data-answer-id]");
  buttons.forEach((button) => { button.disabled = true; });
  try {
    const result = await api("/api/challenge-answer", {
      method: "POST",
      body: JSON.stringify({
        kid_id: getActiveLearnerId(),
        challenge_id: selectedChallengeId,
        answer_id: answerId
      })
    });
    const feedback = document.createElement("div");
    feedback.className = `challenge-feedback ${result.correct ? "good" : "try-again"}`;
    feedback.textContent = result.correct
      ? `${result.feedback} Mission badge earned: ${result.reward}.`
      : `${result.feedback} Hint: ${result.hint}`;
    target.append(feedback);
    if (result.correct) {
      await refreshChallenges();
      const kidId = encodeURIComponent(getActiveLearnerId());
      const surface = await api(`/api/challenge?challenge_id=${encodeURIComponent(selectedChallengeId)}&kid_id=${kidId}`);
      target.innerHTML = renderSurface(surface);
      target.append(feedback);
    } else {
      buttons.forEach((button) => { button.disabled = false; });
    }
  } catch (error) {
    buttons.forEach((button) => { button.disabled = false; });
    showError(target, error);
  }
}

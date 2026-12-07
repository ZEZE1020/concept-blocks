import {escapeHtml, icon} from "./api.js";

const renderers = {
  Hero: (props) => `<header class="challenge-hero">
    ${icon(props.icon || "target", "challenge-icon")}
    <div><h2>${escapeHtml(props.title)}</h2><p>${escapeHtml(props.subtitle)}</p></div>
  </header><p class="challenge-story">${escapeHtml(props.story)}</p>`,
  Prompt: (props) => `<h3 class="challenge-prompt">${escapeHtml(props.text)}</h3>`,
  ChoiceGroup: (props) => `<div class="answer-options" role="group" aria-label="Choose your answer">
    ${props.choices.map((choice) => `<button class="answer-option" type="button" data-answer-id="${escapeHtml(choice.id)}"${props.completed ? " disabled" : ""}>${escapeHtml(choice.label)}</button>`).join("")}
  </div>`,
  HintCard: (props) => `<details class="hint-card"><summary>Need a hint?</summary><p>${escapeHtml(props.text)}</p></details>`,
  ConceptTrail: (props) => `<div class="detail-label">Ideas on this trail</div><div class="challenge-trail">
    ${props.concepts.map((concept) => `<span class="concept-chip" title="${escapeHtml(concept.summary)}">${escapeHtml(concept.name)}</span>`).join("")}
  </div>`,
  Reward: (props) => `<div class="challenge-reward">${icon("trophy", "reward-icon")} Finish the mission to earn: ${escapeHtml(props.title)}</div>`,
  CoachRecommendation: (props) => `<article class="coach-recommendation">
    ${icon(props.icon, "coach-icon")}<div><strong>${escapeHtml(props.title)}</strong><p>${escapeHtml(props.reason)}</p></div>
  </article>`,
  CoachAction: (props) => `<button class="text-action" type="button" data-page="${escapeHtml(props.page)}">${escapeHtml(props.label)} →</button>`
};

export function renderSurface(surface) {
  if (!surface || surface.version !== "conceptblocks.ui.v1" || !Array.isArray(surface.components)) {
    throw new Error("This learning card is not in a supported format.");
  }
  return surface.components.map((component) => {
    const render = renderers[component.type];
    if (!render || !component.props || typeof component.props !== "object") {
      throw new Error(`Unsupported learning card component: ${component.type}`);
    }
    return render(component.props);
  }).join("");
}

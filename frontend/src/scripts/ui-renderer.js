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
  GuidePath: (props) => {
    const concept = props.concept;
    const challenge = props.challenge;
    const project = props.project;
    const idea = concept
      ? `<h3>${escapeHtml(concept.name)}</h3>
        <p>${escapeHtml(concept.summary)}</p>
        <p class="guide-status">Current status: ${escapeHtml(concept.status)} · ${concept.attempts} tries</p>
        <p class="guide-analogy">${escapeHtml(concept.kid_analogy)}</p>
        <a class="text-action" href="/lessons/${encodeURIComponent(concept.id)}/">Open the mini lesson →</a>`
      : `<h3>Your project trail is ready</h3>
        <p>Every required concept is mastered. Choose the project to start building.</p>`;
    const challengeAction = challenge
      ? `<a class="button button-primary" href="/challenges/?challenge=${encodeURIComponent(challenge.id)}">Practice with ${escapeHtml(challenge.title)}</a>`
      : "";
    const relationshipPath = challenge
      ? "Project -[USES_CONCEPT]-> Concept <-[NEEDS_CONCEPT]- Challenge"
      : "Project -[USES_CONCEPT]-> Concept";
    return `<article class="guide-path-card">
      <p class="eyebrow">${props.ready ? "Ready to build" : "Your next connected step"}</p>
      ${idea}
      <p class="guide-graph-path"><span>Connected by the graph</span><code>${relationshipPath}</code></p>
      <div class="guide-path-actions">
        ${challengeAction}
        <a class="button button-quiet-dark" href="/projects/?project=${encodeURIComponent(project.id)}">View ${escapeHtml(project.title)} readiness</a>
      </div>
    </article>`;
  },
  Reward: (props) => `<div class="challenge-reward">${icon("trophy", "reward-icon")} Finish the mission to earn: ${escapeHtml(props.title)}</div>`,
  CoachRecommendation: (props) => `<article class="coach-recommendation">
    ${icon(props.icon, "coach-icon")}<div><strong>${escapeHtml(props.title)}</strong><p>${escapeHtml(props.reason)}</p></div>
  </article>`,
  CoachAction: (props) => {
    if (props.page !== "map" && props.page !== "projects") {
      throw new Error(`Unsupported coach destination: ${escapeHtml(props.page)}`);
    }
    const path = props.page === "map" ? "/explore/" : "/projects/";
    const concept = props.page === "map" && typeof props.conceptId === "string"
      ? `?concept=${encodeURIComponent(props.conceptId)}`
      : "";
    return `<a class="text-action" href="${path}${concept}">${escapeHtml(props.label)} →</a>`;
  }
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

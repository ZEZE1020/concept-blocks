import {api, getActiveLearnerId, showError} from "./api.js";
import {iconForConcept} from "./icons.js";
import {renderSurface} from "./ui-renderer.js";

export async function loadCoach() {
  const target = document.querySelector("#coach-surface");
  try {
    const kidId = encodeURIComponent(getActiveLearnerId());
    const {recommendations} = await api(`/api/recommendations?kid_id=${kidId}`);
    const components = recommendations.length
      ? recommendations.slice(0, 2).flatMap((concept) => [
        {
          type: "CoachRecommendation",
          props: {
            icon: iconForConcept(concept.id),
            title: `Try ${concept.name}`,
            reason: concept.summary
          }
        },
        {
          type: "CoachAction",
          props: {
            page: "map",
            conceptId: concept.id,
            label: `Explore ${concept.name}`
          }
        }
      ])
      : [{
        type: "CoachRecommendation",
        props: {
          icon: "trophy",
          title: "Every idea is mastered!",
          reason: "Pick a mini-project or a new challenge to keep exploring."
        }
      }, {type: "CoachAction", props: {page: "projects", label: "Choose a project"}}];
    target.innerHTML = renderSurface({
      version: "conceptblocks.ui.v1",
      surface: "coach",
      components
    });
  } catch (error) {
    showError(target, error);
  }
}

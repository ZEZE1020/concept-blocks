import {api, escapeHtml, getActiveLearnerId, setActiveLearnerId} from "./api.js";

async function initLearnerPicker() {
  const picker = document.querySelector("#learner-picker");
  if (!picker) return;
  if (location.pathname === "/account/") return;

  try {
    const {account} = await api("/api/auth/session");
    if (!account) {
      setActiveLearnerId("kid_1");
      picker.replaceChildren(new Option("Demo learner · read-only", "kid_1"));
      picker.disabled = true;
      document.documentElement.dataset.demoMode = "true";
      const label = picker.closest("label");
      if (label) label.firstChild.textContent = "Exploring as ";
      const accountLink = document.querySelector(".account-nav");
      if (accountLink) accountLink.textContent = "Sign in";
      return;
    }
    const {learners} = await api("/api/learners");
    if (!learners.length) {
      picker.replaceChildren(new Option("No enrolled learners", ""));
      picker.disabled = true;
      return;
    }

    const savedId = getActiveLearnerId();
    const activeId = learners.some((learner) => learner.kid_id === savedId)
      ? savedId
      : learners[0].kid_id;
    setActiveLearnerId(activeId);
    picker.innerHTML = learners.map((learner) =>
      `<option value="${escapeHtml(learner.kid_id)}">${escapeHtml(learner.display_name)}</option>`
    ).join("");
    picker.value = activeId;
    picker.disabled = false;
    document.documentElement.dataset.demoMode = "false";
    picker.addEventListener("change", () => {
      setActiveLearnerId(picker.value);
      window.location.reload();
    });
  } catch (error) {
    picker.replaceChildren(new Option("Profiles unavailable", ""));
    picker.disabled = true;
    const errorTarget = document.querySelector("#learner-picker-error");
    if (errorTarget) errorTarget.textContent = error.message;
  }
}

initLearnerPicker();

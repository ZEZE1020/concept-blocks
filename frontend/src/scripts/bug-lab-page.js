import {showError} from "./api.js";
import {initBugLab} from "./bugs.js";

async function startBugLab() {
  const target = document.querySelector("#diagnosis-result");
  try {
    const bugLab = await initBugLab();
    const mistakeId = new URLSearchParams(window.location.search).get("mistake");
    if (mistakeId) bugLab.selectMistake(mistakeId);
  } catch (error) {
    showError(target, error);
  }
}

startBugLab();

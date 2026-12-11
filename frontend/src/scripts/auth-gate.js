import {api} from "./api.js";

if (location.pathname !== "/account/") {
  try {
    const {account} = await api("/api/auth/session");
    if (!account) {
      document.documentElement.dataset.demoMode = "true";
    } else if (account.role === "guardian") {
      const {learners} = await api("/api/learners");
      if (!learners.length) location.replace("/account/");
    } else {
      document.documentElement.dataset.demoMode = "false";
    }
  } catch {
    document.documentElement.dataset.demoMode = "true";
  }
}

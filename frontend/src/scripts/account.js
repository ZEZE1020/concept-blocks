import {api, escapeHtml, getCsrfToken, setActiveLearnerId, setCsrfToken} from "./api.js";

const forms = ["login-form", "register-form", "forgot-form", "reset-form"];
const params = new URLSearchParams(location.hash.slice(1));
const message = document.querySelector("#account-message");

function showMessage(text, isError = false) {
  message.textContent = text;
  message.classList.toggle("error-message", isError);
}

function showForm(id) {
  for (const formId of forms) {
    document.getElementById(formId).hidden = formId !== id;
  }
  document.querySelector("#learner-form").hidden = true;
  document.querySelector("#class-form").hidden = true;
  document.querySelector("#account-title").textContent =
    id === "register-form" ? "Create an adult account" :
    id === "forgot-form" ? "Reset your password" :
    id === "reset-form" ? "Choose a new password" : "Sign in";
  document.querySelector("#account-eyebrow").textContent =
    id === "register-form" ? "A grown-up space" :
    id === "forgot-form" || id === "reset-form" ? "Account help" :
    "A grown-up space";
}

function formData(form) {
  return Object.fromEntries(new FormData(form));
}

function bindForm(id, endpoint, onSuccess) {
  const form = document.getElementById(id);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submit = form.querySelector("button[type=submit]");
    submit.disabled = true;
    showMessage("Working…");
    try {
      const payload = {...formData(form)};
      if (params.has("verify")) payload.token = params.get("verify");
      if (params.has("reset")) payload.token = params.get("reset");
      const result = await api(endpoint, {method: "POST", body: JSON.stringify(payload)});
      if (result.csrf_token) setCsrfToken(result.csrf_token);
      form.reset();
      await onSuccess(result);
    } catch (error) {
      showMessage(error.message, true);
    } finally {
      submit.disabled = false;
    }
  });
}

async function loadLearners() {
  const {learners} = await api("/api/learners");
  const target = document.querySelector("#learner-list");
  target.innerHTML = learners.length
    ? `<div class="account-learner-list">${learners.map((learner) => `
      <label class="account-learner">
        <input type="radio" name="active_learner" value="${escapeHtml(learner.kid_id)}" ${learner.kid_id === localStorage.getItem("conceptblocks.activeLearnerId") ? "checked" : ""} />
        <span><strong>${escapeHtml(learner.display_name)}</strong><small>${learner.mastered} mastered · ${learner.stuck} needs support</small></span>
      </label>
    `).join("")}</div>`
    : '<p class="empty-note">Add a learner profile to begin.</p>';
  target.querySelectorAll("[name=active_learner]").forEach((input) => {
    input.addEventListener("change", () => {
      setActiveLearnerId(input.value);
      showMessage("Active learner updated.");
    });
  });
}

async function loadClasses(account) {
  const target = document.querySelector("#class-management");
  const {groups} = await api("/api/groups");
  if (account.role === "educator") {
    const groupsWithLearners = await Promise.all(groups.map(async (group) => ({
      ...group,
      learners: (await api(`/api/groups/${encodeURIComponent(group.id)}/learners`)).learners
    })));
    target.innerHTML = `
      <form id="create-group-form" class="account-form">
        <label>Class name<input name="name" maxlength="80" required /></label>
        <button class="button button-primary" type="submit">Create class</button>
      </form>
      ${groupsWithLearners.map((group) => `<article class="account-group">
        <strong>${escapeHtml(group.name)}</strong>
        <p>Class code ending ${escapeHtml(group.join_code_hint)} · share the full code privately with guardians</p>
        <ul>${group.learners.map((learner) => `<li>${escapeHtml(learner.display_name)} · ${learner.mastered} mastered · ${learner.stuck} needs support</li>`).join("") || "<li>No learners enrolled yet.</li>"}</ul>
      </article>`).join("")}
      <form id="invite-guardian-form" class="account-form">
        <label>Invite guardian by email<input name="email" type="email" maxlength="254" required /></label>
        <label>Your class<select name="group_id" required>${groups.map((group) => `<option value="${escapeHtml(group.id)}">${escapeHtml(group.name)}</option>`).join("")}</select></label>
        <button class="button button-primary" type="submit" ${groups.length ? "" : "disabled"}>Send guardian invitation</button>
      </form>`;
    document.querySelector("#create-group-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const result = await api("/api/groups", {method: "POST", body: JSON.stringify(formData(event.currentTarget))});
        showMessage(`Class created. Share this one-time code with guardians: ${result.group.join_code}`);
        await loadClasses(account);
      } catch (error) {
        showMessage(error.message, true);
      }
    });
    document.querySelector("#invite-guardian-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const {group_id, email} = formData(event.currentTarget);
        const result = await api(`/api/groups/${encodeURIComponent(group_id)}/invitations`, {method: "POST", body: JSON.stringify({email})});
        showMessage(result.message);
      } catch (error) {
        showMessage(error.message, true);
      }
    });
    return;
  }
  const learnerOptions = [...document.querySelectorAll("[name=active_learner]")];
  target.innerHTML = `
    <form id="join-group-form" class="account-form">
      <label>Class code<input name="code" maxlength="16" required /></label>
      <label>Learner<select name="learner_id" required>${learnerOptions.map((input) => `<option value="${escapeHtml(input.value)}">${escapeHtml(input.parentElement.innerText)}</option>`).join("")}</select></label>
      <button class="button button-primary" type="submit" ${learnerOptions.length ? "" : "disabled"}>Join class and share progress</button>
    </form>
    <div class="account-group-list">${groups.map((group) => `<article class="account-group">
      <p><strong>${escapeHtml(group.name)}</strong> · educator ${escapeHtml(group.educator_name)}</p>
      ${learnerOptions.map((input) => `<button class="account-link" type="button" data-leave-group="${escapeHtml(group.id)}" data-leave-learner="${escapeHtml(input.value)}">Remove ${escapeHtml(input.parentElement.innerText)} from class</button>`).join("")}
    </article>`).join("")}</div>`;
  const joinForm = document.querySelector("#join-group-form");
  joinForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const result = await api("/api/groups/join", {method: "POST", body: JSON.stringify(formData(joinForm))});
      showMessage(result.message);
      await loadClasses(account);
    } catch (error) {
      showMessage(error.message, true);
    }
  });
  target.querySelectorAll("[data-leave-group]").forEach((button) => {
    button.addEventListener("click", async () => {
      try {
        await api(`/api/groups/${encodeURIComponent(button.dataset.leaveGroup)}/learners/${encodeURIComponent(button.dataset.leaveLearner)}`, {method: "DELETE"});
        showMessage("Learner access to this class has been revoked.");
        await loadClasses(account);
      } catch (error) {
        showMessage(error.message, true);
      }
    });
  });
}

async function showInvitationReview() {
  const token = params.get("invite");
  if (!token) return;
  const invitation = await api("/api/invitations/details", {
    method: "POST",
    body: JSON.stringify({token})
  });
  const target = document.querySelector("#invitation-review");
  target.hidden = false;
  target.innerHTML = `
    <h2>Class invitation: ${escapeHtml(invitation.group)}</h2>
    <p>${escapeHtml(invitation.educator)} invited a learner to share progress with this class.</p>
    <form id="accept-invitation-form" class="account-form">
      <label>Choose a learner<select name="learner_id" required>${invitation.learners.map((learner) => `<option value="${escapeHtml(learner.kid_id)}">${escapeHtml(learner.display_name)}</option>`).join("")}</select></label>
      <button class="button button-primary" type="submit" ${invitation.learners.length ? "" : "disabled"}>Accept and share this learner's progress</button>
    </form>`;
  const form = document.querySelector("#accept-invitation-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const result = await api("/api/invitations/accept", {method: "POST", body: JSON.stringify({token, ...formData(form)})});
      showMessage(result.message);
      history.replaceState(null, "", "/account/");
      target.hidden = true;
      params.delete("invite");
    } catch (error) {
      showMessage(error.message, true);
    }
  });
}

async function showAccount(account) {
  document.querySelector("#account-title").textContent = `Welcome, ${account.display_name}`;
  document.querySelector("#account-description").textContent = `${account.role === "guardian" ? "Guardian" : "Educator"} account · ${account.email}`;
  document.querySelector("#account-eyebrow").textContent = "Your learning space";
  for (const id of forms) document.getElementById(id).hidden = true;
  const learnerForm = document.querySelector("#learner-form");
  const classForm = document.querySelector("#class-form");
  learnerForm.hidden = account.role !== "guardian";
  classForm.hidden = false;
  document.querySelector("#signout-button").hidden = false;
  document.querySelector("#delete-account-button").hidden = false;
  if (account.role === "guardian") await loadLearners();
  await loadClasses(account);
  if (account.role === "guardian" && params.has("invite")) await showInvitationReview();

  learnerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      const result = await api("/api/learners", {method: "POST", body: JSON.stringify(formData(learnerForm))});
      setActiveLearnerId(result.learner.kid_id);
      await loadLearners();
      learnerForm.reset();
      showMessage("Learner profile added.");
      if (params.has("invite")) await showInvitationReview();
    } catch (error) {
      showMessage(error.message, true);
    }
  }, {once: true});
}

document.querySelectorAll("[data-show]").forEach((button) => {
  button.addEventListener("click", () => showForm(button.dataset.show));
});

bindForm("register-form", "/api/auth/register", async (result) => showMessage(result.message));
bindForm("login-form", "/api/auth/login", async (result) => {
  if (result.account?.role === "guardian") {
    const {learners} = await api("/api/learners");
    if (learners.length && !localStorage.getItem("conceptblocks.activeLearnerId")) {
      setActiveLearnerId(learners[0].kid_id);
    }
  }
  const next = params.get("next");
  const safeNext = next?.startsWith("/") && !next.startsWith("//") && !next.includes("\\")
    ? next
    : "/";
  location.assign(params.has("invite")
    ? `/account/#invite=${encodeURIComponent(params.get("invite"))}`
    : safeNext);
});
bindForm("forgot-form", "/api/auth/forgot-password", async (result) => showMessage(result.message));
bindForm("reset-form", "/api/auth/reset-password", async (result) => {
  showMessage(result.message);
  history.replaceState(null, "", "/account/");
  showForm("login-form");
});

document.querySelector("#signout-button").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", {method: "POST"});
    localStorage.removeItem("conceptblocks.activeLearnerId");
    location.assign("/account/");
  } catch (error) {
    showMessage(error.message, true);
  }
});

document.querySelector("#delete-account-button").addEventListener("click", async () => {
  if (!window.confirm("Delete your account and learner profiles? This cannot be undone.")) return;
  const password = window.prompt("Enter your password to confirm account deletion.");
  if (!password) return;
  try {
    await api("/api/auth/account", {method: "DELETE", body: JSON.stringify({password})});
    localStorage.removeItem("conceptblocks.activeLearnerId");
    location.assign("/account/");
  } catch (error) {
    showMessage(error.message, true);
  }
});

async function initialize() {
  try {
    await getCsrfToken();
    if (params.has("verify")) {
      const result = await api("/api/auth/verify", {method: "POST", body: JSON.stringify({token: params.get("verify")})});
      showMessage(result.message);
      history.replaceState(null, "", "/account/");
      showForm("login-form");
      return;
    }
    if (params.has("reset")) {
      showForm("reset-form");
      return;
    }
    if (params.has("invite")) {
      showForm("login-form");
      showMessage("Sign in with the invited guardian email to review this class invitation.");
    }
    const {account, csrf_token} = await api("/api/auth/session");
    if (csrf_token) setCsrfToken(csrf_token);
    if (account) {
      await showAccount(account);
    } else if (params.has("invite")) {
      showMessage("Sign in with the invited guardian email to accept this class invitation.");
    }
  } catch (error) {
    showMessage(error.message, true);
  }
}

initialize();

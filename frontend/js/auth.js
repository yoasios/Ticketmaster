"use strict";

const Auth = {
  // Usability guard only; the backend enforces real authorization.
  async requireLogin() {
    try {
      await Api.protectedCheck();
      return true;
    } catch (err) {
      if (err.status === 401 || err.status === 403) {
        goToLogin();
        return false;
      }
      const box = $("#page-alert");
      if (box) notify(box, "error", err.message);
      return false;
    }
  },

  async logout() {
    try {
      await Api.logout();
      if (typeof Notifications !== "undefined") Notifications.clearStored();
      location.href = "login.html";
    } catch (err) {
      window.alert("Log out failed: " + err.message);
    }
  }
};

function safeNext() {
  const next = new URLSearchParams(location.search).get("next");
  return next && /^[A-Za-z0-9_-]+\.html(\?[A-Za-z0-9_=&%.-]*)?$/.test(next) ? next : "index.html";
}

function initLoginPage() {
  renderNav("login");
  const form = $("#login-form");
  const box = $("#page-alert");
  const btn = $("#submit-btn");

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!form.reportValidity()) return;
    box.replaceChildren();
    setBusy(btn, true, "Logging in…");
    try {
      await Api.login(form.elements.email.value.trim(), form.elements.password.value);
      if (typeof Notifications !== "undefined") Notifications.clearStored();
      location.href = safeNext();
    } catch (err) {
      notify(box, "error", err.message);
      setBusy(btn, false);
    }
  });
}

function initRegisterPage() {
  renderNav("register");
  const form = $("#register-form");
  const box = $("#page-alert");
  const btn = $("#submit-btn");

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!form.reportValidity()) return;
    const f = form.elements;
    if (f.password.value !== f.confirm.value) {
      notify(box, "error", "The two passwords do not match.");
      return;
    }
    box.replaceChildren();
    setBusy(btn, true, "Creating account…");
    try {
      await Api.signin(f.email.value.trim(), f.username.value.trim(), f.password.value);
      if (typeof Notifications !== "undefined") Notifications.clearStored();
      location.href = "index.html";
    } catch (err) {
      notify(box, "error", err.message);
      setBusy(btn, false);
    }
  });
}

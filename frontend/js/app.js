const authForm = document.querySelector("#auth-form");
const authToggle = document.querySelector("#auth-toggle");
const authError = document.querySelector("#auth-error");
let isRegistering = false;

if (localStorage.getItem("askmydocs_token")) {
  window.location.replace("/chat");
}

function renderAuthMode() {
  document.querySelector("#auth-eyebrow").textContent = isRegistering ? "START YOUR LIBRARY" : "WELCOME BACK";
  document.querySelector("#auth-title").textContent = isRegistering ? "Create your account" : "Sign in to your library";
  document.querySelector("#auth-description").textContent = isRegistering
    ? "A private home for the documents you want to understand."
    : "Your documents are right where you left them.";
  document.querySelector("#auth-submit").innerHTML = isRegistering
    ? 'Create account <span aria-hidden="true">→</span>'
    : 'Sign in <span aria-hidden="true">→</span>';
  document.querySelector("#auth-switch-copy").textContent = isRegistering ? "Already have an account?" : "New here?";
  authToggle.textContent = isRegistering ? "Sign in" : "Create an account";
  document.querySelector("#password").autocomplete = isRegistering ? "new-password" : "current-password";
  document.querySelector("#password").minLength = isRegistering ? 12 : 1;
}

authToggle.addEventListener("click", () => {
  isRegistering = !isRegistering;
  authError.hidden = true;
  renderAuthMode();
});

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  authError.hidden = true;
  const submitButton = document.querySelector("#auth-submit");
  submitButton.disabled = true;
  const formData = new FormData(authForm);
  const endpoint = isRegistering ? "/auth/register" : "/auth/login";
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: formData.get("email"),
        password: formData.get("password"),
      }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "Unable to authenticate. Please try again.");
    }
    if (isRegistering) {
      isRegistering = false;
      renderAuthMode();
      document.querySelector("#auth-description").textContent = "Account created. Sign in to continue.";
      authForm.reset();
      return;
    }
    localStorage.setItem("askmydocs_token", data.access_token);
    localStorage.setItem("askmydocs_email", formData.get("email"));
    window.location.assign("/chat");
  } catch (error) {
    authError.textContent = error.message;
    authError.hidden = false;
  } finally {
    submitButton.disabled = false;
  }
});

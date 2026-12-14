(() => {
  const step1Form = document.getElementById("step1-form");
  const step2Form = document.getElementById("step2-form");
  const enrollPanel = document.getElementById("mfa-enroll-panel");
  const qrImg = document.getElementById("mfa-qr-img");
  const manualSecret = document.getElementById("mfa-manual-secret");
  const errorBox = document.getElementById("auth-error");
  const totpInput = document.getElementById("totp-code");
  const backBtn = document.getElementById("btn-back");

  let challengeToken = "";

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.classList.remove("hidden");
  }

  function clearError() {
    errorBox.textContent = "";
    errorBox.classList.add("hidden");
  }

  step1Form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clearError();
    const username = document.getElementById("username").value.trim();
    const password = document.getElementById("password").value;
    const btn = document.getElementById("btn-step1");
    btn.disabled = true;

    try {
      const resp = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        showError(data.detail || "No fue posible validar las credenciales.");
        return;
      }

      challengeToken = data.challenge_token;
      step1Form.classList.add("hidden");
      step2Form.classList.remove("hidden");

      if (data.step === "enroll_mfa") {
        qrImg.src = data.qr_data_url;
        manualSecret.textContent = data.manual_secret;
        enrollPanel.classList.remove("hidden");
      } else {
        enrollPanel.classList.add("hidden");
      }
      totpInput.value = "";
      totpInput.focus();
    } catch {
      showError("Error de red al conectar con el servidor.");
    } finally {
      btn.disabled = false;
    }
  });

  step2Form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    clearError();
    const btn = document.getElementById("btn-step2");
    btn.disabled = true;

    try {
      const resp = await fetch("/api/auth/verify-mfa", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          challenge_token: challengeToken,
          totp_code: totpInput.value.trim(),
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        showError(data.detail || "Código de verificación inválido.");
        return;
      }
      window.location.replace("/");
    } catch {
      showError("Error de red al verificar el código.");
    } finally {
      btn.disabled = false;
    }
  });

  backBtn.addEventListener("click", () => {
    clearError();
    challengeToken = "";
    step2Form.classList.add("hidden");
    step1Form.classList.remove("hidden");
  });
})();

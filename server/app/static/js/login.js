(() => {
  const bootstrapForm = document.getElementById("bootstrap-form");
  const bootstrapBanner = document.getElementById("bootstrap-banner");
  const step1Form = document.getElementById("step1-form");
  const step2Form = document.getElementById("step2-form");
  const enrollPanel = document.getElementById("mfa-enroll-panel");
  const qrImg = document.getElementById("mfa-qr-img");
  const manualSecret = document.getElementById("mfa-manual-secret");
  const errorBox = document.getElementById("auth-error");
  const totpInput = document.getElementById("totp-code");
  const rememberDeviceInput = document.getElementById("remember-device");
  const backBtn = document.getElementById("btn-back");
  const authSubtitle = document.getElementById("auth-subtitle");

  let challengeToken = "";
  let cameFromBootstrap = false;

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.classList.remove("hidden");
  }

  function clearError() {
    errorBox.textContent = "";
    errorBox.classList.add("hidden");
  }

  function openMfaStep(data) {
    challengeToken = data.challenge_token;
    if (bootstrapForm) bootstrapForm.classList.add("hidden");
    if (bootstrapBanner) bootstrapBanner.classList.add("hidden");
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
  }

  if (bootstrapForm) {
    bootstrapForm.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      clearError();
      const username = document.getElementById("boot-username").value.trim();
      const password = document.getElementById("boot-password").value;
      const confirmVal = document.getElementById("boot-password-confirm").value;

      if (password.length < 12) {
        showError("La contraseña maestra debe tener al menos 12 caracteres.");
        return;
      }
      if (password !== confirmVal) {
        showError("Las contraseñas no coinciden.");
        return;
      }

      const btn = document.getElementById("btn-bootstrap");
      btn.disabled = true;

      try {
        const resp = await fetch("/api/auth/bootstrap", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ username, password }),
        });
        const data = await resp.json();
        if (!resp.ok) {
          showError(data.detail || "No fue posible completar el registro inicial.");
          return;
        }
        cameFromBootstrap = true;
        if (authSubtitle) {
          authSubtitle.textContent = "Vincula tu aplicación 2FA para finalizar";
        }
        openMfaStep(data);
      } catch {
        showError("Error de red al conectar con el servidor.");
      } finally {
        btn.disabled = false;
      }
    });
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
      cameFromBootstrap = false;
      openMfaStep(data);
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
          remember_device: rememberDeviceInput ? rememberDeviceInput.checked : true,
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
    if (cameFromBootstrap) {
      if (authSubtitle) {
        authSubtitle.textContent = "Acceso remoto autenticado con doble factor";
      }
      step1Form.classList.remove("hidden");
      return;
    }
    if (bootstrapForm) {
      bootstrapForm.classList.remove("hidden");
      if (bootstrapBanner) bootstrapBanner.classList.remove("hidden");
    } else {
      step1Form.classList.remove("hidden");
    }
  });
})();

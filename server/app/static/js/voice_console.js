(() => {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

  // Topbar & Navigation
  const tabVoice = document.getElementById("tab-voice");
  const tabAudit = document.getElementById("tab-audit");
  const viewVoice = document.getElementById("view-voice");
  const viewAudit = document.getElementById("view-audit");
  const btnTheme = document.getElementById("btn-theme");
  const btnLogout = document.getElementById("btn-logout");
  const tunnelDot = document.getElementById("tunnel-dot");
  const tunnelLabel = document.getElementById("tunnel-label");

  // Voice Console Elements
  const btnOrb = document.getElementById("btn-orb");
  const orbCaption = document.getElementById("orb-caption");
  const orbRingInner = document.getElementById("orb-ring-inner");
  const orbRingOuter = document.getElementById("orb-ring-outer");
  const voiceHeading = document.getElementById("voice-heading");
  const voiceSubtitle = document.getElementById("voice-subtitle");
  const liveCardLabel = document.getElementById("live-card-label");
  const liveCardBody = document.getElementById("live-card-body");
  const btnToggleMic = document.getElementById("btn-toggle-mic");
  const btnCancelTask = document.getElementById("btn-cancel-task");
  const btnNewChat = document.getElementById("btn-new-chat");
  const btnToggleKeyboard = document.getElementById("btn-toggle-keyboard");
  const manualForm = document.getElementById("manual-form");
  const manualInput = document.getElementById("manual-input");

  // Active Context Bar & Modal
  const btnOpenContext = document.getElementById("btn-open-context");
  const activeContextKind = document.getElementById("active-context-kind");
  const activeContextTitle = document.getElementById("active-context-title");
  const contextModal = document.getElementById("context-modal");
  const btnCloseModal = document.getElementById("btn-close-modal");
  const sheetTabConvs = document.getElementById("sheet-tab-convs");
  const sheetTabProjs = document.getElementById("sheet-tab-projs");
  const sheetSearch = document.getElementById("sheet-search");
  const sheetList = document.getElementById("sheet-list");

  // Audit Elements
  const filterSearch = document.getElementById("filter-search");
  const filterProject = document.getElementById("filter-project");
  const filterStatus = document.getElementById("filter-status");
  const btnRefreshLogs = document.getElementById("btn-refresh-logs");
  const auditList = document.getElementById("audit-list");
  const auditCount = document.getElementById("audit-count");

  // Application State
  let ws = null;
  let continuousMode = false;
  let isWorking = false;
  let isSpeaking = false;
  let activeConversationId = "";
  let activeConversationTitle = "";
  let activeProjectFolder = "";
  let sheetMode = "conversations";
  let cachedConversations = [];
  let cachedProjects = [];

  // Speech & WebAudio State
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  let recognition = null;
  let audioCtx = null;
  let analyser = null;
  let micStream = null;
  let rafId = null;

  const savedTheme = localStorage.getItem("alvoice_theme") || "dark";
  document.documentElement.setAttribute("data-theme", savedTheme);

  btnTheme.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("alvoice_theme", next);
  });

  function switchMainView(target) {
    if (target === "audit") {
      viewVoice.classList.add("hidden");
      viewAudit.classList.remove("hidden");
      tabVoice.classList.remove("active");
      tabAudit.classList.add("active");
      loadAuditLogs();
    } else {
      viewAudit.classList.add("hidden");
      viewVoice.classList.remove("hidden");
      tabAudit.classList.remove("active");
      tabVoice.classList.add("active");
    }
  }

  tabVoice.addEventListener("click", () => switchMainView("voice"));
  tabAudit.addEventListener("click", () => switchMainView("audit"));

  btnLogout.addEventListener("click", async () => {
    stopContinuousVoice();
    await fetch("/api/auth/logout", {
      method: "POST",
      headers: { "X-CSRF-Token": csrfToken },
    });
    window.location.replace("/login");
  });

  function updateContextBanner() {
    if (activeConversationId) {
      activeContextKind.textContent = activeProjectFolder
        ? `Conversación Activa · ${activeProjectFolder}`
        : "Conversación Activa";
      activeContextTitle.textContent = activeConversationTitle || activeConversationId;
    } else if (activeProjectFolder) {
      activeContextKind.textContent = "Nuevo Chat en Proyecto Local";
      activeContextTitle.textContent = activeProjectFolder;
    } else {
      activeContextKind.textContent = "Conversación Nueva";
      activeContextTitle.textContent = "Toca para elegir chat existente o proyecto local";
    }
  }

  function setOrbVisualState(state, heading, subtitle) {
    btnOrb.setAttribute("data-state", state);
    if (state === "listening") {
      orbCaption.textContent = "ESCUCHANDO";
      btnToggleMic.textContent = "Silenciar Micrófono";
    } else if (state === "working") {
      orbCaption.textContent = "EJECUTANDO";
    } else if (state === "speaking") {
      orbCaption.textContent = "RESPONDIENDO";
    } else {
      orbCaption.textContent = "INICIAR VOZ";
      btnToggleMic.textContent = "Activar Escucha Continua";
      orbRingInner.style.setProperty("--orb-scale", "1");
      orbRingOuter.style.setProperty("--orb-scale", "1");
    }
    if (heading) voiceHeading.textContent = heading;
    if (subtitle !== undefined) voiceSubtitle.textContent = subtitle;
  }

  // WebSocket Connection
  function connectWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${proto}//${window.location.host}/ws/voice`);

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      handleServerEvent(msg);
    };

    ws.onclose = (ev) => {
      if (ev.code === 4401) {
        window.location.replace("/login");
        return;
      }
      setTimeout(connectWebSocket, 2500);
    };
  }

  function handleServerEvent(msg) {
    if (msg.type === "execution_started") {
      isWorking = true;
      btnCancelTask.classList.remove("hidden");
      activeConversationId = msg.conversation_id || activeConversationId;
      activeProjectFolder = msg.project_folder || activeProjectFolder;
      updateContextBanner();
      setOrbVisualState("working", "Ejecutando en estación local...", `Instrucción: "${msg.prompt}"`);
      liveCardLabel.textContent = "En Ejecución";
      liveCardBody.textContent = `Procesando solicitud en ${activeProjectFolder || "la estación"}...`;
      return;
    }

    if (msg.type === "execution_progress") {
      setOrbVisualState(
        "working",
        "Trabajando en el código...",
        `Herramienta activa: ${msg.last_tool} (paso ${msg.step_count})`
      );
      return;
    }

    if (msg.type === "execution_completed") {
      isWorking = false;
      btnCancelTask.classList.add("hidden");
      activeConversationId = msg.conversation_id || activeConversationId;
      activeConversationTitle = msg.conversation_title || activeConversationTitle;
      activeProjectFolder = msg.project_folder || activeProjectFolder;
      updateContextBanner();

      liveCardLabel.textContent = "Resultado Final (Guardado en Logs)";
      liveCardBody.textContent = msg.final_result || "";
      speakResponse(msg.spoken_summary || "Tarea completada.");
      return;
    }

    if (msg.type === "execution_cancelled") {
      isWorking = false;
      btnCancelTask.classList.add("hidden");
      liveCardLabel.textContent = "Ejecución Detenida";
      liveCardBody.textContent = "La operación fue cancelada y registrada en auditoría.";
      speakResponse("Ejecución cancelada.");
      return;
    }

    if (msg.type === "execution_error") {
      isWorking = false;
      btnCancelTask.classList.add("hidden");
      liveCardLabel.textContent = "Error de Conexión / Ejecución";
      liveCardBody.textContent = msg.error || "No se pudo completar la acción.";
      speakResponse("Ocurrió un inconveniente al comunicar con la estación local.");
    }
  }

  function dispatchPrompt(text) {
    const clean = (text || "").trim();
    if (!clean) return;

    const lower = clean.toLowerCase();
    if (isWorking && (lower === "detener" || lower === "cancela" || lower === "cancelar ejecución" || lower === "para")) {
      sendCancel();
      return;
    }

    if (!ws || ws.readyState !== WebSocket.OPEN) {
      liveCardLabel.textContent = "Reconectando canal...";
      liveCardBody.textContent = "Espera un segundo mientras se restablece el WebSocket.";
      return;
    }

    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    isSpeaking = false;

    ws.send(
      JSON.stringify({
        action: "utterance",
        prompt: clean,
        conversation_id: activeConversationId,
        project_folder: activeProjectFolder,
      })
    );
  }

  function sendCancel() {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ action: "cancel" }));
    }
  }

  btnCancelTask.addEventListener("click", sendCancel);

  btnNewChat.addEventListener("click", () => {
    activeConversationId = "";
    activeConversationTitle = "";
    updateContextBanner();
    liveCardLabel.textContent = "Nuevo Chat Preparado";
    liveCardBody.textContent = activeProjectFolder
      ? `Listo para crear una nueva conversación en ${activeProjectFolder}.`
      : "Habla para iniciar una conversación nueva.";
  });

  btnToggleKeyboard.addEventListener("click", () => {
    manualForm.classList.toggle("hidden");
    if (!manualForm.classList.contains("hidden")) {
      manualInput.focus();
    }
  });

  manualForm.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const val = manualInput.value.trim();
    if (!val) return;
    manualInput.value = "";
    dispatchPrompt(val);
  });

  // Spoken TTS Reply with Auto-Resume of Continuous Listening
  function speakResponse(text) {
    if (!("speechSynthesis" in window)) {
      resumeListeningIfContinuous();
      return;
    }
    window.speechSynthesis.cancel();
    isSpeaking = true;
    if (recognition) {
      try { recognition.stop(); } catch {}
    }

    setOrbVisualState("speaking", "Respondiendo...", text.slice(0, 140));
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "es-CO";
    utter.rate = 1.04;

    utter.onend = () => {
      isSpeaking = false;
      resumeListeningIfContinuous();
    };
    utter.onerror = () => {
      isSpeaking = false;
      resumeListeningIfContinuous();
    };
    window.speechSynthesis.speak(utter);
  }

  function resumeListeningIfContinuous() {
    if (!continuousMode) {
      setOrbVisualState("idle", "Conversación en pausa", "Toca el núcleo para reanudar la escucha continua.");
      return;
    }
    setOrbVisualState("listening", "Escuchando continuamente...", "Habla cuando quieras dar la siguiente instrucción.");
    if (recognition) {
      try { recognition.start(); } catch {}
    }
  }

  async function startAcousticVisualizer() {
    try {
      micStream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const source = audioCtx.createMediaStreamSource(micStream);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      const dataArray = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        if (!continuousMode) return;
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) sum += dataArray[i];
        const avg = sum / dataArray.length / 255;
        const innerScale = (1 + avg * 0.42).toFixed(3);
        const outerScale = (1 + avg * 0.68).toFixed(3);
        orbRingInner.style.setProperty("--orb-scale", innerScale);
        orbRingOuter.style.setProperty("--orb-scale", outerScale);
        rafId = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      voiceSubtitle.textContent = "Permite el acceso al micrófono en el navegador para usar voz continua.";
    }
  }

  function stopAcousticVisualizer() {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = null;
    if (micStream) {
      micStream.getTracks().forEach((t) => t.stop());
      micStream = null;
    }
    if (audioCtx) {
      audioCtx.close().catch(() => {});
      audioCtx = null;
    }
  }

  function initSpeechRecognition() {
    if (!SpeechRecognition) return null;
    const rec = new SpeechRecognition();
    rec.lang = "es-CO";
    rec.continuous = true;
    rec.interimResults = true;

    rec.onresult = (event) => {
      if (isSpeaking) return;
      let interim = "";
      let finalChunk = "";
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalChunk += transcript + " ";
        } else {
          interim += transcript;
        }
      }
      if (interim.trim()) {
        voiceSubtitle.textContent = `"${interim.trim()}..."`;
      }
      if (finalChunk.trim()) {
        voiceSubtitle.textContent = `"${finalChunk.trim()}"`;
        dispatchPrompt(finalChunk.trim());
      }
    };

    rec.onend = () => {
      if (continuousMode && !isSpeaking) {
        setTimeout(() => {
          if (continuousMode && !isSpeaking) {
            try { rec.start(); } catch {}
          }
        }, 250);
      }
    };

    rec.onerror = (ev) => {
      if (ev.error === "not-allowed") {
        stopContinuousVoice();
        voiceSubtitle.textContent = "Acceso al micrófono bloqueado por el navegador.";
      }
    };
    return rec;
  }

  async function startContinuousVoice() {
    if (!SpeechRecognition) {
      manualForm.classList.remove("hidden");
      voiceSubtitle.textContent = "Este navegador no expone Web Speech continuo; usa Chrome/Edge móvil o el cuadro inferior.";
      return;
    }
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
      isSpeaking = false;
    }
    continuousMode = true;
    if (!recognition) recognition = initSpeechRecognition();
    await startAcousticVisualizer();
    setOrbVisualState("listening", "Escuchando continuamente...", "Habla con naturalidad; no necesitas volver a tocar la pantalla.");
    try { recognition.start(); } catch {}
  }

  function stopContinuousVoice() {
    continuousMode = false;
    isSpeaking = false;
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    if (recognition) {
      try { recognition.stop(); } catch {}
    }
    stopAcousticVisualizer();
    setOrbVisualState("idle", "Conversación continua en espera", "Toca el núcleo central cuando quieras retomar la voz.");
  }

  function toggleVoice() {
    if (isSpeaking && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      isSpeaking = false;
      resumeListeningIfContinuous();
      return;
    }
    if (continuousMode) {
      stopContinuousVoice();
    } else {
      startContinuousVoice();
    }
  }

  btnOrb.addEventListener("click", toggleVoice);
  btnToggleMic.addEventListener("click", toggleVoice);

  // Workstation Tunnel Health Polling
  async function refreshWorkstationStatus() {
    try {
      const resp = await fetch("/api/workspace/status");
      if (resp.status === 401) {
        window.location.replace("/login");
        return;
      }
      const data = await resp.json();
      if (data.online) {
        tunnelDot.className = "status-dot online";
        tunnelLabel.textContent = `Estación en línea · ${data.latency_ms} ms`;
      } else {
        tunnelDot.className = "status-dot offline";
        tunnelLabel.textContent = "Túnel desconectado";
      }
    } catch {
      tunnelDot.className = "status-dot offline";
      tunnelLabel.textContent = "Sin conexión";
    }
  }

  // Context Picker Modal (Conversations & Local Repositories)
  async function openContextModal() {
    contextModal.classList.remove("hidden");
    sheetSearch.value = "";
    sheetList.textContent = "Cargando desde la estación local...";
    try {
      const [convResp, projResp] = await Promise.all([
        fetch("/api/workspace/conversations?limit=50"),
        fetch("/api/workspace/projects"),
      ]);
      if (convResp.ok) {
        const cData = await convResp.json();
        cachedConversations = cData.conversations || [];
      }
      if (projResp.ok) {
        const pData = await projResp.json();
        cachedProjects = pData.projects || [];
      }
      renderSheetItems();
    } catch {
      sheetList.textContent = "No fue posible consultar la estación local.";
    }
  }

  function renderSheetItems() {
    const q = sheetSearch.value.trim().toLowerCase();
    sheetList.innerHTML = "";

    if (sheetMode === "conversations") {
      const filtered = cachedConversations.filter(
        (c) =>
          !q ||
          (c.title || "").toLowerCase().includes(q) ||
          (c.project_name || "").toLowerCase().includes(q)
      );
      if (!filtered.length) {
        sheetList.textContent = "No se encontraron conversaciones.";
        return;
      }
      filtered.forEach((c) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sheet-item";
        const left = document.createElement("div");
        const title = document.createElement("div");
        title.className = "sheet-item-title";
        title.textContent = c.title;
        const sub = document.createElement("div");
        sub.className = "sheet-item-sub";
        sub.textContent = `${c.project_name || "General"} · ${c.run_state === "RUN_STATE_RUNNING" ? "En ejecución" : "Disponible"}`;
        left.appendChild(title);
        left.appendChild(sub);
        btn.appendChild(left);

        btn.addEventListener("click", async () => {
          activeConversationId = c.id;
          activeConversationTitle = c.title;
          activeProjectFolder = c.project_name || "";
          updateContextBanner();
          contextModal.classList.add("hidden");
          liveCardLabel.textContent = `Conversación Seleccionada · ${c.title}`;
          liveCardBody.textContent = "Cargando último contexto de la conversación...";
          const detailResp = await fetch(`/api/workspace/conversations/${encodeURIComponent(c.id)}`);
          if (detailResp.ok) {
            const detail = await detailResp.json();
            liveCardBody.textContent = detail.final_result || "Conversación lista para recibir instrucciones por voz.";
          }
        });
        sheetList.appendChild(btn);
      });
    } else {
      const filtered = cachedProjects.filter((p) => !q || p.folder.toLowerCase().includes(q));
      if (!filtered.length) {
        sheetList.textContent = "No se encontraron carpetas de proyectos.";
        return;
      }
      filtered.forEach((p) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sheet-item";
        const left = document.createElement("div");
        const title = document.createElement("div");
        title.className = "sheet-item-title";
        title.textContent = p.folder;
        const sub = document.createElement("div");
        sub.className = "sheet-item-sub";
        sub.textContent = `${(p.vcs || "").toUpperCase()}${p.branch ? " · rama " + p.branch : ""}`;
        left.appendChild(title);
        left.appendChild(sub);
        btn.appendChild(left);

        btn.addEventListener("click", () => {
          activeConversationId = "";
          activeConversationTitle = "";
          activeProjectFolder = p.folder;
          updateContextBanner();
          contextModal.classList.add("hidden");
          liveCardLabel.textContent = `Proyecto Seleccionado · ${p.folder}`;
          liveCardBody.textContent = `Tu próxima instrucción por voz creará un chat conectado directamente a ${p.folder}.`;
        });
        sheetList.appendChild(btn);
      });
    }
  }

  btnOpenContext.addEventListener("click", openContextModal);
  btnCloseModal.addEventListener("click", () => contextModal.classList.add("hidden"));
  contextModal.addEventListener("click", (ev) => {
    if (ev.target === contextModal) contextModal.classList.add("hidden");
  });

  sheetTabConvs.addEventListener("click", () => {
    sheetMode = "conversations";
    sheetTabConvs.className = "btn btn-primary";
    sheetTabProjs.className = "btn btn-ghost";
    renderSheetItems();
  });

  sheetTabProjs.addEventListener("click", () => {
    sheetMode = "projects";
    sheetTabProjs.className = "btn btn-primary";
    sheetTabConvs.className = "btn btn-ghost";
    renderSheetItems();
  });

  sheetSearch.addEventListener("input", renderSheetItems);

  // Audit Logs View Logic
  async function loadAuditLogs() {
    const params = new URLSearchParams({
      search: filterSearch.value.trim(),
      project_folder: filterProject.value,
      status: filterStatus.value,
      limit: "60",
    });
    const resp = await fetch(`/api/audit/logs?${params.toString()}`);
    if (!resp.ok) return;
    const data = await resp.json();
    auditCount.textContent = `${data.total} registros`;

    const currentProj = filterProject.value;
    filterProject.innerHTML = '<option value="">Todos los proyectos</option>';
    (data.projects || []).forEach((proj) => {
      const opt = document.createElement("option");
      opt.value = proj;
      opt.textContent = proj;
      if (proj === currentProj) opt.selected = true;
      filterProject.appendChild(opt);
    });

    auditList.innerHTML = "";
    if (!data.items || !data.items.length) {
      const empty = document.createElement("div");
      empty.className = "log-card";
      empty.textContent = "Aún no hay ejecuciones registradas con los filtros actuales.";
      auditList.appendChild(empty);
      return;
    }

    data.items.forEach((item) => {
      const card = document.createElement("article");
      card.className = "log-card";

      const top = document.createElement("div");
      top.className = "log-card-top";

      const badges = document.createElement("div");
      badges.style.display = "flex";
      badges.style.gap = "0.45rem";
      badges.style.flexWrap = "wrap";
      badges.style.alignItems = "center";

      const stBadge = document.createElement("span");
      const stLower = (item.status || "COMPLETED").toLowerCase();
      stBadge.className = `badge badge-${stLower === "completed" ? "completed" : stLower === "cancelled" ? "cancelled" : "error"}`;
      stBadge.textContent = item.status;
      badges.appendChild(stBadge);

      if (item.project_folder) {
        const pBadge = document.createElement("span");
        pBadge.className = "badge badge-project";
        pBadge.textContent = item.project_folder;
        badges.appendChild(pBadge);
      }

      const titleSpan = document.createElement("strong");
      titleSpan.style.fontSize = "0.88rem";
      titleSpan.textContent = item.conversation_title || item.conversation_id;
      badges.appendChild(titleSpan);

      const metaRight = document.createElement("div");
      metaRight.className = "tabular-nums";
      metaRight.style.fontSize = "0.78rem";
      metaRight.style.color = "var(--text-muted)";
      const dt = item.finished_at ? new Date(item.finished_at).toLocaleString() : "";
      const secs = ((item.duration_ms || 0) / 1000).toFixed(1);
      metaRight.textContent = `${dt} · ${secs}s`;

      top.appendChild(badges);
      top.appendChild(metaRight);

      const promptDiv = document.createElement("div");
      promptDiv.className = "log-prompt";
      promptDiv.textContent = `Instrucción: "${item.prompt_text}"`;

      const resDiv = document.createElement("div");
      resDiv.className = "log-result";
      resDiv.textContent = item.final_result;

      card.appendChild(top);
      card.appendChild(promptDiv);
      card.appendChild(resDiv);

      if (item.files_affected && item.files_affected.length) {
        const filesDiv = document.createElement("div");
        filesDiv.className = "log-files";
        filesDiv.textContent = `Archivos intervenidos: ${item.files_affected.join(", ")}`;
        card.appendChild(filesDiv);
      }

      if (item.conversation_id && item.conversation_id !== "unassigned") {
        const actionsDiv = document.createElement("div");
        actionsDiv.style.marginTop = "0.65rem";
        const resumeBtn = document.createElement("button");
        resumeBtn.type = "button";
        resumeBtn.className = "btn btn-ghost";
        resumeBtn.style.padding = "0.38rem 0.75rem";
        resumeBtn.style.fontSize = "0.78rem";
        resumeBtn.textContent = "Retomar conversación por voz";
        resumeBtn.addEventListener("click", () => {
          activeConversationId = item.conversation_id;
          activeConversationTitle = item.conversation_title;
          activeProjectFolder = item.project_folder || "";
          updateContextBanner();
          liveCardLabel.textContent = `Conversación Retomada · ${item.conversation_title}`;
          liveCardBody.textContent = item.final_result;
          switchMainView("voice");
        });
        actionsDiv.appendChild(resumeBtn);
        card.appendChild(actionsDiv);
      }

      auditList.appendChild(card);
    });
  }

  btnRefreshLogs.addEventListener("click", loadAuditLogs);
  filterProject.addEventListener("change", loadAuditLogs);
  filterStatus.addEventListener("change", loadAuditLogs);
  filterSearch.addEventListener("input", () => {
    clearTimeout(filterSearch._t);
    filterSearch._t = setTimeout(loadAuditLogs, 280);
  });

  updateContextBanner();
  connectWebSocket();
  refreshWorkstationStatus();
  setInterval(refreshWorkstationStatus, 15000);
})();

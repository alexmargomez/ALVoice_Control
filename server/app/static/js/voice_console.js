(() => {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const initialHasSshKey = document.querySelector('meta[name="has-ssh-key"]')?.content === "true";

  // Header & Slide-Over Menu
  const btnOpenContext = document.getElementById("btn-open-context");
  const activeContextTitle = document.getElementById("active-context-title");
  const contextRunningBadge = document.getElementById("context-running-badge");
  const toastBanner = document.getElementById("toast-banner");
  const toastMessage = document.getElementById("toast-message");
  const btnToastOpen = document.getElementById("btn-toast-open");
  const btnToastClose = document.getElementById("btn-toast-close");
  const tunnelDot = document.getElementById("tunnel-dot");
  const tunnelLabel = document.getElementById("tunnel-label");
  const btnRefreshChat = document.getElementById("btn-refresh-chat");
  const btnNewChat = document.getElementById("btn-new-chat");
  const btnOpenMenu = document.getElementById("btn-open-menu");
  const btnCloseMenu = document.getElementById("btn-close-menu");
  const menuDrawer = document.getElementById("menu-drawer");
  const sshAlertDot = document.getElementById("ssh-alert-dot");
  const navGoVoice = document.getElementById("nav-go-voice");
  const navGoAudit = document.getElementById("nav-go-audit");
  const navGoSsh = document.getElementById("nav-go-ssh");
  const navInstallApp = document.getElementById("nav-install-app");
  const menuInstallBadge = document.getElementById("menu-install-badge");
  const navNotifications = document.getElementById("nav-notifications");
  const menuNotifBadge = document.getElementById("menu-notif-badge");
  const btnTheme = document.getElementById("btn-theme");
  const themeLabel = document.getElementById("theme-label");
  const btnLogout = document.getElementById("btn-logout");

  // Install PWA Modal Elements
  const installModal = document.getElementById("install-modal");
  const btnCloseInstall = document.getElementById("btn-close-install");
  const installAlreadyBox = document.getElementById("install-already-box");
  const installActionArea = document.getElementById("install-action-area");
  const btnTriggerPwaInstall = document.getElementById("btn-trigger-pwa-install");
  const installFeedback = document.getElementById("install-feedback");

  // File Diff & Source Inspector Elements
  const fileInspectorModal = document.getElementById("file-inspector-modal");
  const btnCloseInspector = document.getElementById("btn-close-inspector");
  const inspectorFilename = document.getElementById("inspector-filename");
  const inspectorDiffStats = document.getElementById("inspector-diff-stats");
  const inspectorSubpath = document.getElementById("inspector-subpath");
  const inspectorTabDiff = document.getElementById("inspector-tab-diff");
  const inspectorTabCode = document.getElementById("inspector-tab-code");
  const inspectorSourceBadge = document.getElementById("inspector-source-badge");
  const inspectorBody = document.getElementById("inspector-body");

  // Main Views
  const viewVoice = document.getElementById("view-voice");
  const viewSsh = document.getElementById("view-ssh");
  const viewAudit = document.getElementById("view-audit");
  const btnSshBack = document.getElementById("btn-ssh-back");
  const btnAuditBack = document.getElementById("btn-audit-back");

  // Conversation Stream & Unified Composer
  const chatStream = document.getElementById("chat-stream");
  const pullRefreshIndicator = document.getElementById("pull-refresh-indicator");
  const pullRefreshText = document.getElementById("pull-refresh-text");
  const emptyState = document.getElementById("empty-state");
  const emptyHeading = document.getElementById("empty-heading");
  const emptySubtitle = document.getElementById("empty-subtitle");
  const btnEmptyPickProject = document.getElementById("btn-empty-pick-project");
  const btnClearProject = document.getElementById("btn-clear-project");
  const emptyFavorites = document.getElementById("empty-favorites");
  const messagesList = document.getElementById("messages-list");
  const voiceLiveBar = document.getElementById("voice-live-bar");
  const voiceLiveText = document.getElementById("voice-live-text");
  const btnMuteMic = document.getElementById("btn-mute-mic");
  const btnDiscardAudio = document.getElementById("btn-discard-audio");
  const btnCancelTask = document.getElementById("btn-cancel-task");
  const newChatModelBar = document.getElementById("new-chat-model-bar");
  const btnModelNeon = document.getElementById("btn-model-neon");
  const btnModelCarbon = document.getElementById("btn-model-carbon");
  const manualForm = document.getElementById("manual-form");
  const manualInput = document.getElementById("manual-input");
  const btnSendText = document.getElementById("btn-send-text");
  const btnDictateAudio = document.getElementById("btn-dictate-audio");
  const iconDictateMic = document.getElementById("icon-dictate-mic");
  const iconDictateStop = document.getElementById("icon-dictate-stop");
  const btnVoiceToggle = document.getElementById("btn-voice-toggle");
  const micBtnWrap = btnVoiceToggle ? btnVoiceToggle.closest(".mic-btn-wrap") : null;
  const micHalo = document.getElementById("mic-halo");
  const iconMicDefault = document.getElementById("icon-mic-default");
  const iconMicActive = document.getElementById("icon-mic-active");

  // Context Bottom Sheet
  const contextModal = document.getElementById("context-modal");
  const btnCloseModal = document.getElementById("btn-close-modal");
  const sheetTabConvs = document.getElementById("sheet-tab-convs");
  const sheetTabProjs = document.getElementById("sheet-tab-projs");
  const sheetSearch = document.getElementById("sheet-search");
  const sheetList = document.getElementById("sheet-list");

  // SSH Subview Elements
  const sshKeyForm = document.getElementById("ssh-key-form");
  const sshKeyLabel = document.getElementById("ssh-key-label");
  const sshPubkeyInput = document.getElementById("ssh-pubkey-input");
  const btnSaveSshKey = document.getElementById("btn-save-ssh-key");
  const sshFeedback = document.getElementById("ssh-feedback");
  const sshEnvPreview = document.getElementById("ssh-env-preview");
  const sshPortBadge = document.getElementById("ssh-port-badge");
  const btnCopyEnv = document.getElementById("btn-copy-env");
  const btnRotateSecret = document.getElementById("btn-rotate-secret");
  const sshKeysCount = document.getElementById("ssh-keys-count");
  const sshKeysList = document.getElementById("ssh-keys-list");
  const btnGoVoice = document.getElementById("btn-go-voice");

  // Audit Subview Elements
  const filterSearch = document.getElementById("filter-search");
  const filterProject = document.getElementById("filter-project");
  const filterStatus = document.getElementById("filter-status");
  const btnRefreshLogs = document.getElementById("btn-refresh-logs");
  const auditList = document.getElementById("audit-list");
  const auditCount = document.getElementById("audit-count");

  // State
  let ws = null;
  let voiceMode = "off"; // "off" | "dictate" | "continuous"
  let continuousMode = false;
  let isWorking = false;
  let isSpeaking = false;
  let activeConversationId = "";
  let activeConversationTitle = "";
  let activeProjectFolder = "";
  const ALLOWED_NEW_MODELS = ["gemini-4-neon-medium", "gemini-4-carbon-medium"];
  const storedModel = localStorage.getItem("alvoice_new_chat_model") || "";
  let selectedNewChatModel = ALLOWED_NEW_MODELS.includes(storedModel) ? storedModel : "gemini-4-neon-medium";
  let sheetMode = "conversations";
  let cachedConversations = [];
  let cachedProjects = [];
  let latestSshConfig = null;
  let workingRowEl = null;
  let deferredInstallPrompt = null;
  let wakeLockSentinel = null;
  let currentInspectorData = null;
  let inspectorActiveTab = "diff";
  let pendingNewTurn = false;
  const workingConversationIds = new Set();
  const knownRunStates = new Map();
  const recentlyNotifiedAt = new Map();
  let swRegistration = null;
  let toastHideTimer = null;
  let toastTargetConv = null;
  let convPollTimer = null;
  let activeConvLiveTimer = null;
  let activeConvSignature = "";
  let activeConvUpdatedAt = "";
  let isRefreshingWorkspace = false;
  const lastSpokenSigByConv = new Map();
  const wsHandledCompletionAt = new Map();

  // Speech & WebAudio
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  const isMobileDevice = /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || "");
  const langFallbacks = ["es-CO", "es-ES", "es", ""];
  let langFallbackIndex = 0;
  let recognition = null;
  let isRecognitionActive = false;
  let pendingStartMode = "";
  let restartTimer = null;
  let speechWatchdogTimer = null;
  let speechUnlocked = false;
  let visualizerBlocked = isMobileDevice;
  let networkErrorCount = 0;
  let lastDispatchedPrompt = "";
  let lastDispatchedAt = 0;
  let dictateBuffer = "";
  let dictateInterim = "";
  let isMicMuted = false;
  let audioCtx = null;
  let analyser = null;
  let micStream = null;
  let rafId = null;
  const ttsAudio = new Audio();
  ttsAudio.preload = "auto";
  let ttsObjectUrl = "";
  let ttsAbortController = null;

  // Dynamic Visual Viewport Height Sync (prevents mobile bottom bar / keyboard clipping)
  function syncViewportHeight() {
    const vv = window.visualViewport;
    const h = vv ? Math.round(vv.height) : window.innerHeight;
    if (h > 120) {
      document.documentElement.style.setProperty("--app-height", `${h}px`);
    }
  }
  syncViewportHeight();
  window.addEventListener("resize", syncViewportHeight);
  window.addEventListener("orientationchange", () => setTimeout(syncViewportHeight, 120));
  if (window.visualViewport) {
    window.visualViewport.addEventListener("resize", syncViewportHeight);
    window.visualViewport.addEventListener("scroll", syncViewportHeight);
  }
  if ("speechSynthesis" in window && typeof window.speechSynthesis.addEventListener === "function") {
    window.speechSynthesis.addEventListener("voiceschanged", () => window.speechSynthesis.getVoices());
  }

  // Theme Setup
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("alvoice_theme", theme);
    if (themeLabel) {
      themeLabel.textContent = theme === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro";
    }
  }
  applyTheme(localStorage.getItem("alvoice_theme") || "dark");

  btnTheme.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
  });

  // View & Drawer Navigation
  function closeDrawer() {
    menuDrawer.classList.add("hidden");
  }

  function switchMainView(target) {
    closeDrawer();
    viewVoice.classList.toggle("hidden", target !== "voice");
    viewSsh.classList.toggle("hidden", target !== "ssh");
    viewAudit.classList.toggle("hidden", target !== "audit");

    if (target === "audit") {
      loadAuditLogs();
    } else if (target === "ssh") {
      loadSshConfiguration();
    }
  }

  btnOpenMenu.addEventListener("click", () => menuDrawer.classList.remove("hidden"));
  btnCloseMenu.addEventListener("click", closeDrawer);
  menuDrawer.addEventListener("click", (ev) => {
    if (ev.target === menuDrawer) closeDrawer();
  });

  navGoVoice.addEventListener("click", () => switchMainView("voice"));
  navGoAudit.addEventListener("click", () => switchMainView("audit"));
  navGoSsh.addEventListener("click", () => switchMainView("ssh"));
  btnSshBack.addEventListener("click", () => switchMainView("voice"));
  btnAuditBack.addEventListener("click", () => switchMainView("voice"));
  btnGoVoice.addEventListener("click", () => switchMainView("voice"));

  btnLogout.addEventListener("click", async () => {
    stopContinuousVoice();
    await fetch("/api/auth/logout", {
      method: "POST",
      headers: { "X-CSRF-Token": csrfToken },
    });
    window.location.replace("/login");
  });

  function syncNewChatModelUi() {
    if (!newChatModelBar) return;
    newChatModelBar.classList.toggle("hidden", Boolean(activeConversationId));
    [btnModelNeon, btnModelCarbon].forEach((btn) => {
      if (!btn) return;
      const isSelected = btn.getAttribute("data-model") === selectedNewChatModel;
      btn.classList.toggle("active", isSelected);
      btn.setAttribute("aria-checked", isSelected ? "true" : "false");
    });
  }

  [btnModelNeon, btnModelCarbon].forEach((btn) => {
    if (!btn) return;
    btn.addEventListener("click", () => {
      const candidate = btn.getAttribute("data-model") || "";
      if (ALLOWED_NEW_MODELS.includes(candidate)) {
        selectedNewChatModel = candidate;
        localStorage.setItem("alvoice_new_chat_model", candidate);
        syncNewChatModelUi();
      }
    });
  });

  function updateContextPill() {
    if (activeConversationId) {
      const label = activeConversationTitle || "Conversación activa";
      activeContextTitle.textContent = activeProjectFolder ? `${activeProjectFolder} · ${label}` : label;
    } else if (activeProjectFolder) {
      activeContextTitle.textContent = `Nuevo chat · ${activeProjectFolder}`;
      emptyHeading.textContent = activeProjectFolder;
      emptySubtitle.textContent = "Elige modelo (Neon o Carbon Medium) y habla o escribe para iniciar.";
    } else {
      activeContextTitle.textContent = "Nueva conversación (Sin proyecto)";
      emptyHeading.textContent = "¿En qué trabajamos?";
      emptySubtitle.textContent = "Chat general sin proyecto · Elige modelo (Neon o Carbon Medium) y habla o escribe.";
    }
    if (btnClearProject) {
      btnClearProject.classList.toggle("hidden", Boolean(activeConversationId) || !activeProjectFolder);
    }
    syncNewChatModelUi();
  }

  function startProjectlessNewChat() {
    activeConversationId = "";
    activeConversationTitle = "";
    activeProjectFolder = "";
    activeConvSignature = "";
    activeConvUpdatedAt = "";
    if (activeConvLiveTimer) {
      clearTimeout(activeConvLiveTimer);
      activeConvLiveTimer = null;
    }
    pendingNewTurn = false;
    isWorking = false;
    btnCancelTask.classList.add("hidden");
    clearWorkingTurn();
    messagesList.innerHTML = "";
    syncEmptyStateVisibility();
    updateContextPill();
    contextModal.classList.add("hidden");
    switchMainView("voice");
  }

  // File Diff & Source Code Inspector Modal
  function parseFileReferenceUrl(rawUrl) {
    let cleaned = (rawUrl || "").trim();
    if (!cleaned.startsWith("file://") && !cleaned.startsWith("/")) {
      return null;
    }
    if (cleaned.startsWith("file://")) {
      cleaned = cleaned.slice("file://".length);
    }
    let pathPart = cleaned;
    let frag = "";
    const hashIdx = cleaned.indexOf("#");
    if (hashIdx !== -1) {
      pathPart = cleaned.slice(0, hashIdx);
      frag = cleaned.slice(hashIdx + 1);
    }
    try {
      pathPart = decodeURIComponent(pathPart);
    } catch {}

    let startLine = 0;
    let endLine = 0;
    const lineMatch = /^L?(\d+)(?:-L?(\d+))?$/i.exec(frag);
    if (lineMatch) {
      startLine = parseInt(lineMatch[1], 10) || 0;
      endLine = lineMatch[2] ? parseInt(lineMatch[2], 10) || startLine : startLine;
    }
    const parts = pathPart.split("/").filter(Boolean);
    const basename = parts[parts.length - 1] || pathPart;
    return { path: pathPart, basename, startLine, endLine };
  }

  function closeFileInspector() {
    if (fileInspectorModal) {
      fileInspectorModal.classList.add("hidden");
    }
  }

  function renderInspectorContent() {
    if (!inspectorBody || !currentInspectorData) return;
    inspectorBody.innerHTML = "";
    const data = currentInspectorData;

    if (inspectorTabDiff && inspectorTabCode) {
      inspectorTabDiff.classList.toggle("active", inspectorActiveTab === "diff");
      inspectorTabCode.classList.toggle("active", inspectorActiveTab === "code");
    }

    if (inspectorActiveTab === "diff") {
      const rawDiff = (data.diff || "").trim();
      if (!rawDiff) {
        const empty = document.createElement("div");
        empty.className = "inspector-empty";
        empty.textContent = "Este archivo no tiene cambios recientes pendientes ni en el último commit. Cambia a la pestaña Código para inspeccionar su contenido.";
        inspectorBody.appendChild(empty);
        return;
      }
      const wrap = document.createElement("div");
      wrap.className = "diff-view";
      rawDiff.split("\n").forEach((line) => {
        const row = document.createElement("div");
        if (line.startsWith("@@")) {
          row.className = "diff-line diff-line-hunk";
        } else if (line.startsWith("+") && !line.startsWith("+++")) {
          row.className = "diff-line diff-line-add";
        } else if (line.startsWith("-") && !line.startsWith("---")) {
          row.className = "diff-line diff-line-del";
        } else if (line.startsWith("---") || line.startsWith("+++") || line.startsWith("diff ") || line.startsWith("index ")) {
          row.className = "diff-line diff-line-meta";
        } else {
          row.className = "diff-line";
        }
        row.textContent = line || " ";
        wrap.appendChild(row);
      });
      inspectorBody.appendChild(wrap);
      return;
    }

    const lines = data.lines || [];
    if (!lines.length) {
      const empty = document.createElement("div");
      empty.className = "inspector-empty";
      empty.textContent = "Archivo vacío.";
      inspectorBody.appendChild(empty);
      return;
    }

    const codeWrap = document.createElement("div");
    codeWrap.className = "code-view";
    let firstHighlightedEl = null;

    lines.forEach((item) => {
      const row = document.createElement("div");
      row.className = item.highlight ? "code-line-row code-line-highlight" : "code-line-row";
      if (item.highlight && !firstHighlightedEl) {
        firstHighlightedEl = row;
      }
      const numSpan = document.createElement("span");
      numSpan.className = "code-line-num tabular-nums";
      numSpan.textContent = String(item.num);
      const txtSpan = document.createElement("span");
      txtSpan.textContent = item.text || " ";
      row.appendChild(numSpan);
      row.appendChild(txtSpan);
      codeWrap.appendChild(row);
    });

    inspectorBody.appendChild(codeWrap);
    if (firstHighlightedEl) {
      requestAnimationFrame(() => {
        firstHighlightedEl.scrollIntoView({ block: "center" });
      });
    }
  }

  async function openFileInspector(filePath, startLine = 0, endLine = 0) {
    if (!fileInspectorModal) return;
    const parts = String(filePath || "").split("/").filter(Boolean);
    const base = parts[parts.length - 1] || filePath;

    fileInspectorModal.classList.remove("hidden");
    inspectorFilename.textContent = base;
    inspectorSubpath.textContent = filePath;
    inspectorDiffStats.classList.add("hidden");
    inspectorSourceBadge.classList.add("hidden");
    inspectorBody.innerHTML = "";
    const loading = document.createElement("div");
    loading.className = "inspector-empty";
    loading.textContent = "Consultando cambios y código en tu estación local...";
    inspectorBody.appendChild(loading);

    try {
      const qs = new URLSearchParams({
        path: filePath,
        start_line: String(startLine || 0),
        end_line: String(endLine || 0),
      });
      const resp = await fetch(`/api/workspace/file-inspect?${qs.toString()}`);
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        loading.textContent = data.detail || "No fue posible abrir este archivo desde la estación local.";
        return;
      }
      currentInspectorData = data;
      inspectorFilename.textContent = data.filename || base;
      inspectorSubpath.textContent = data.repo_name ? `${data.repo_name} · ${data.rel_path}` : data.path;

      if ((data.additions || 0) > 0 || (data.deletions || 0) > 0) {
        inspectorDiffStats.innerHTML = "";
        const addEl = document.createElement("span");
        addEl.className = "stat-add";
        addEl.textContent = `+${data.additions || 0}`;
        const delEl = document.createElement("span");
        delEl.className = "stat-del";
        delEl.textContent = `-${data.deletions || 0}`;
        inspectorDiffStats.appendChild(addEl);
        inspectorDiffStats.appendChild(delEl);
        inspectorDiffStats.classList.remove("hidden");
      }

      if (data.diff_source) {
        inspectorSourceBadge.textContent = data.diff_source;
        inspectorSourceBadge.classList.remove("hidden");
      }

      const hasDiff = Boolean((data.diff || "").trim());
      inspectorActiveTab = hasDiff ? "diff" : "code";
      renderInspectorContent();
    } catch {
      loading.textContent = "Error de conexión al consultar los cambios del archivo.";
    }
  }

  if (btnCloseInspector) {
    btnCloseInspector.addEventListener("click", closeFileInspector);
  }
  if (fileInspectorModal) {
    fileInspectorModal.addEventListener("click", (ev) => {
      if (ev.target === fileInspectorModal) closeFileInspector();
    });
  }
  if (inspectorTabDiff) {
    inspectorTabDiff.addEventListener("click", () => {
      inspectorActiveTab = "diff";
      renderInspectorContent();
    });
  }
  if (inspectorTabCode) {
    inspectorTabCode.addEventListener("click", () => {
      inspectorActiveTab = "code";
      renderInspectorContent();
    });
  }

  function createInteractiveFileChip(filePath) {
    const ref = parseFileReferenceUrl(String(filePath || "")) || {
      path: String(filePath || ""),
      basename: String(filePath || "").split("/").pop() || String(filePath || ""),
      startLine: 0,
      endLine: 0,
    };
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "file-chip file-chip-btn";
    btn.textContent = ref.basename;
    btn.title = `Ver cambios de ${ref.path}`;
    btn.addEventListener("click", () => openFileInspector(ref.path, ref.startLine, ref.endLine));
    return btn;
  }

  // Safe DOM Markdown Renderer (Links, File Diff Pills, Bold, Italic, Code, Quotes, Tables, Lists, Fenced Blocks)
  function appendInlineMarkdown(parent, text) {
    const tokenRe = /\[([^\]]+)\]\(([^)\s]+)\)|`([^`]+)`|\*\*([\s\S]+?)\*\*|\*([^*\n]+)\*/g;
    let lastIdx = 0;
    let match;
    while ((match = tokenRe.exec(text)) !== null) {
      if (match.index > lastIdx) {
        parent.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
      }
      if (match[1] !== undefined && match[2] !== undefined) {
        const rawLabel = match[1].replace(/^[`*\s]+|[`*\s]+$/g, "").trim();
        const rawUrl = match[2].trim();
        const fileRef = parseFileReferenceUrl(rawUrl);
        if (fileRef) {
          const pill = document.createElement("button");
          pill.type = "button";
          pill.className = "md-file-pill";
          pill.title = `Ver cambios en ${fileRef.path}`;

          const isOnlyLineLabel = /^L?\d+(?:-L?\d+)?$/i.test(rawLabel);
          const mainName = isOnlyLineLabel ? fileRef.basename : (rawLabel || fileRef.basename);
          pill.appendChild(document.createTextNode(mainName));

          if (fileRef.startLine > 0) {
            const rangeText =
              fileRef.endLine > fileRef.startLine
                ? `:${fileRef.startLine}-${fileRef.endLine}`
                : `:${fileRef.startLine}`;
            if (isOnlyLineLabel || !mainName.includes(String(fileRef.startLine))) {
              const lineSpan = document.createElement("span");
              lineSpan.className = "md-file-lines tabular-nums";
              lineSpan.textContent = rangeText;
              pill.appendChild(lineSpan);
            }
          }
          pill.addEventListener("click", () =>
            openFileInspector(fileRef.path, fileRef.startLine, fileRef.endLine)
          );
          parent.appendChild(pill);
        } else if (rawUrl.startsWith("https://") || rawUrl.startsWith("http://")) {
          const link = document.createElement("a");
          link.className = "md-link";
          link.href = rawUrl;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = rawLabel || rawUrl;
          parent.appendChild(link);
        } else {
          const code = document.createElement("code");
          code.textContent = rawLabel || rawUrl;
          parent.appendChild(code);
        }
      } else if (match[3] !== undefined) {
        const code = document.createElement("code");
        code.textContent = match[3];
        parent.appendChild(code);
      } else if (match[4] !== undefined) {
        const strong = document.createElement("strong");
        appendInlineMarkdown(strong, match[4]);
        parent.appendChild(strong);
      } else if (match[5] !== undefined) {
        const em = document.createElement("em");
        em.textContent = match[5];
        parent.appendChild(em);
      }
      lastIdx = tokenRe.lastIndex;
    }
    if (lastIdx < text.length) {
      parent.appendChild(document.createTextNode(text.slice(lastIdx)));
    }
  }

  function renderMarkdownTable(container, tableLines) {
    const parsedRows = tableLines
      .map((ln) =>
        ln
          .trim()
          .replace(/^\||\|$/g, "")
          .split("|")
          .map((cell) => cell.trim())
      )
      .filter((cells) => cells.length > 0);
    if (!parsedRows.length) return;

    const isSepRow = (cells) => cells.every((c) => /^:?-{2,}:?$/.test(c));
    const hasHeader = parsedRows.length >= 2 && isSepRow(parsedRows[1]);

    const wrap = document.createElement("div");
    wrap.className = "md-table-wrap";
    const table = document.createElement("table");
    table.className = "md-table";

    if (hasHeader) {
      const thead = document.createElement("thead");
      const tr = document.createElement("tr");
      parsedRows[0].forEach((cell) => {
        const th = document.createElement("th");
        appendInlineMarkdown(th, cell);
        tr.appendChild(th);
      });
      thead.appendChild(tr);
      table.appendChild(thead);
    }

    const bodyRows = hasHeader ? parsedRows.slice(2) : parsedRows.filter((r) => !isSepRow(r));
    if (bodyRows.length) {
      const tbody = document.createElement("tbody");
      bodyRows.forEach((cells) => {
        const tr = document.createElement("tr");
        cells.forEach((cell) => {
          const td = document.createElement("td");
          appendInlineMarkdown(td, cell);
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
    }

    wrap.appendChild(table);
    container.appendChild(wrap);
  }

  function renderProseBlocks(container, blockText) {
    const lines = blockText.split("\n");
    let listEl = null;
    let listKind = "";
    let paraLines = [];
    let quoteLines = [];
    let tableLines = [];

    const flushPara = () => {
      if (!paraLines.length) return;
      const p = document.createElement("p");
      appendInlineMarkdown(p, paraLines.join(" "));
      container.appendChild(p);
      paraLines = [];
    };

    const flushList = () => {
      if (listEl) {
        container.appendChild(listEl);
        listEl = null;
        listKind = "";
      }
    };

    const flushQuote = () => {
      if (!quoteLines.length) return;
      const bq = document.createElement("blockquote");
      bq.className = "md-quote";
      appendInlineMarkdown(bq, quoteLines.join(" "));
      container.appendChild(bq);
      quoteLines = [];
    };

    const flushTable = () => {
      if (!tableLines.length) return;
      renderMarkdownTable(container, tableLines);
      tableLines = [];
    };

    const flushAll = () => {
      flushPara();
      flushList();
      flushQuote();
      flushTable();
    };

    for (const rawLine of lines) {
      const trimmed = rawLine.trim();
      if (!trimmed) {
        flushAll();
        continue;
      }

      if (/^\|.+\|$/.test(trimmed)) {
        flushPara();
        flushList();
        flushQuote();
        tableLines.push(trimmed);
        continue;
      }
      flushTable();

      if (/^(?:---|\*\*\*|___)$/.test(trimmed)) {
        flushAll();
        const hr = document.createElement("hr");
        hr.className = "md-hr";
        container.appendChild(hr);
        continue;
      }

      const quoteMatch = /^>\s*(.*)$/.exec(trimmed);
      if (quoteMatch) {
        flushPara();
        flushList();
        if (quoteMatch[1] && !/^\[!(?:NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]$/i.test(quoteMatch[1])) {
          quoteLines.push(quoteMatch[1]);
        }
        continue;
      }
      flushQuote();

      const headingMatch = /^(#{1,4})\s+(.+)$/.exec(trimmed);
      if (headingMatch) {
        flushAll();
        const level = Math.min(4, Math.max(2, headingMatch[1].length));
        const h = document.createElement(`h${level}`);
        appendInlineMarkdown(h, headingMatch[2]);
        container.appendChild(h);
        continue;
      }

      const ulMatch = /^[-*]\s+(.+)$/.exec(trimmed);
      if (ulMatch) {
        flushPara();
        if (listKind !== "ul") {
          flushList();
          listEl = document.createElement("ul");
          listKind = "ul";
        }
        const li = document.createElement("li");
        appendInlineMarkdown(li, ulMatch[1]);
        listEl.appendChild(li);
        continue;
      }

      const olMatch = /^\d+\.\s+(.+)$/.exec(trimmed);
      if (olMatch) {
        flushPara();
        if (listKind !== "ol") {
          flushList();
          listEl = document.createElement("ol");
          listKind = "ol";
        }
        const li = document.createElement("li");
        appendInlineMarkdown(li, olMatch[1]);
        listEl.appendChild(li);
        continue;
      }

      flushList();
      paraLines.push(trimmed);
    }
    flushAll();
  }

  function renderMarkdownInto(container, rawMarkdown) {
    container.innerHTML = "";
    const text = (rawMarkdown || "")
      .replace(/<resumen_voz>[\s\S]*?<\/resumen_voz>/gi, "")
      .trim();
    if (!text) return;

    const fenceRe = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
    let lastIdx = 0;
    let match;

    while ((match = fenceRe.exec(text)) !== null) {
      if (match.index > lastIdx) {
        renderProseBlocks(container, text.slice(lastIdx, match.index));
      }
      const lang = match[1] || "código";
      const codeBody = match[2].replace(/\n$/, "");

      const wrap = document.createElement("div");
      wrap.className = "code-block-wrap";

      const head = document.createElement("div");
      head.className = "code-block-head";
      const langSpan = document.createElement("span");
      langSpan.textContent = lang;
      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "code-copy-btn";
      copyBtn.textContent = "Copiar";
      copyBtn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(codeBody);
          copyBtn.textContent = "Copiado";
          setTimeout(() => { copyBtn.textContent = "Copiar"; }, 1500);
        } catch {}
      });
      head.appendChild(langSpan);
      head.appendChild(copyBtn);

      const pre = document.createElement("pre");
      const codeEl = document.createElement("code");
      codeEl.textContent = codeBody;
      pre.appendChild(codeEl);

      wrap.appendChild(head);
      wrap.appendChild(pre);
      container.appendChild(wrap);

      lastIdx = fenceRe.lastIndex;
    }

    if (lastIdx < text.length) {
      renderProseBlocks(container, text.slice(lastIdx));
    }
  }

  function scrollChatToBottom() {
    requestAnimationFrame(() => {
      chatStream.scrollTop = chatStream.scrollHeight;
    });
  }

  function syncEmptyStateVisibility() {
    const hasMessages = messagesList.children.length > 0;
    emptyState.classList.toggle("hidden", hasMessages);
  }

  function appendUserTurn(text) {
    const row = document.createElement("div");
    row.className = "msg-row msg-row-user";
    const bubble = document.createElement("div");
    bubble.className = "msg-bubble-user";
    bubble.textContent = text;
    row.appendChild(bubble);
    messagesList.appendChild(row);
    syncEmptyStateVisibility();
    scrollChatToBottom();
  }

  function showWorkingTurn(statusText) {
    if (!workingRowEl) {
      workingRowEl = document.createElement("div");
      workingRowEl.className = "msg-row msg-row-assistant";
      const badge = document.createElement("div");
      badge.className = "msg-status-inline";
      const dot = document.createElement("span");
      dot.className = "pulse-dot";
      const label = document.createElement("span");
      label.className = "working-label";
      badge.appendChild(dot);
      badge.appendChild(label);
      workingRowEl.appendChild(badge);
      messagesList.appendChild(workingRowEl);
      syncEmptyStateVisibility();
    }
    const lbl = workingRowEl.querySelector(".working-label");
    if (lbl) lbl.textContent = statusText;
    scrollChatToBottom();
  }

  function clearWorkingTurn() {
    if (workingRowEl && workingRowEl.parentNode) {
      workingRowEl.parentNode.removeChild(workingRowEl);
    }
    workingRowEl = null;
  }

  function appendAssistantTurn(markdownText, filesAffected = []) {
    clearWorkingTurn();
    const clean = (markdownText || "").trim();
    if (!clean && (!filesAffected || !filesAffected.length)) return;

    const row = document.createElement("div");
    row.className = "msg-row msg-row-assistant";

    const prose = document.createElement("div");
    prose.className = "msg-prose";
    renderMarkdownInto(prose, clean || "Operación completada.");
    row.appendChild(prose);

    if (filesAffected && filesAffected.length) {
      const filesRow = document.createElement("div");
      filesRow.className = "msg-files-row";
      filesAffected.slice(0, 10).forEach((fp) => {
        filesRow.appendChild(createInteractiveFileChip(fp));
      });
      row.appendChild(filesRow);
    }

    messagesList.appendChild(row);
    syncEmptyStateVisibility();
    scrollChatToBottom();
  }

  function renderFullConversationHistory(messages, fallbackText = "") {
    clearWorkingTurn();
    messagesList.innerHTML = "";
    if (Array.isArray(messages) && messages.length > 0) {
      messages.forEach((m) => {
        if (m.role === "user") {
          appendUserTurn(m.text);
        } else {
          appendAssistantTurn(m.text);
        }
      });
    } else if (fallbackText) {
      appendAssistantTurn(fallbackText);
    }
    syncEmptyStateVisibility();
    scrollChatToBottom();
  }

  // Unified Voice Visual State
  function setVoiceUiState(state, liveMessage) {
    const isDictating = state === "dictating";
    if (btnDictateAudio) {
      btnDictateAudio.setAttribute("data-state", isDictating ? "dictating" : "idle");
      iconDictateMic.classList.toggle("hidden", isDictating);
      iconDictateStop.classList.toggle("hidden", !isDictating);
    }

    const contState = isDictating ? "idle" : state;
    btnVoiceToggle.setAttribute("data-state", contState);
    const activeContVisual =
      contState === "listening" || contState === "working" || contState === "speaking" || contState === "muted";
    const enlargeListening = contState === "listening" || contState === "speaking";
    if (micBtnWrap) {
      micBtnWrap.classList.toggle("is-active", enlargeListening);
    }
    iconMicDefault.classList.toggle("hidden", activeContVisual);
    iconMicActive.classList.toggle("hidden", !activeContVisual);
    micHalo.classList.toggle("is-passive-pulse", contState === "listening" && (visualizerBlocked || !micStream));
    voiceLiveBar.setAttribute("data-active-mode", state);

    if (btnMuteMic) {
      const showMute = voiceMode === "continuous";
      btnMuteMic.classList.toggle("hidden", !showMute);
      btnMuteMic.classList.toggle("is-muted", isMicMuted);
      btnMuteMic.setAttribute("aria-pressed", isMicMuted ? "true" : "false");
      btnMuteMic.textContent = isMicMuted ? "Activar mic" : "Silenciar mic";
    }
    if (btnDiscardAudio) {
      btnDiscardAudio.classList.toggle("hidden", voiceMode !== "dictate");
    }

    if (state === "idle" && !isWorking) {
      voiceLiveBar.classList.add("hidden");
      micHalo.style.setProperty("--mic-scale", "1");
    } else {
      voiceLiveBar.classList.remove("hidden");
      if (liveMessage) voiceLiveText.textContent = liveMessage;
    }
  }

  // Auto-expanding Textarea & Send Button Visibility
  function syncComposerHeight() {
    manualInput.style.height = "auto";
    manualInput.style.height = `${Math.min(manualInput.scrollHeight, 132)}px`;
    const hasText = manualInput.value.trim().length > 0;
    btnSendText.classList.toggle("hidden", !hasText);
  }

  manualInput.addEventListener("input", syncComposerHeight);
  manualInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey && window.innerWidth >= 768) {
      ev.preventDefault();
      manualForm.requestSubmit();
    }
  });

  manualForm.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const val = manualInput.value.trim();
    if (!val) return;
    unlockSpeechSynthesis();
    manualInput.value = "";
    syncComposerHeight();
    dispatchPrompt(val);
  });

  // WebSocket Lifecycle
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

  function playCompletionChime() {
    if (isSpeaking) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      const now = ctx.currentTime;
      [587.33, 880].forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + idx * 0.11);
        gain.gain.setValueAtTime(0.001, now + idx * 0.11);
        gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.11 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.11 + 0.22);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(now + idx * 0.11);
        osc.stop(now + idx * 0.11 + 0.24);
      });
      setTimeout(() => ctx.close().catch(() => {}), 500);
    } catch {}
  }

  function syncNotificationsUi() {
    if (!menuNotifBadge) return;
    if (!("Notification" in window)) {
      menuNotifBadge.textContent = "No disp.";
      menuNotifBadge.className = "badge badge-project";
      return;
    }
    const perm = Notification.permission;
    if (perm === "granted") {
      menuNotifBadge.textContent = "Activas";
      menuNotifBadge.className = "badge badge-completed";
    } else if (perm === "denied") {
      menuNotifBadge.textContent = "Bloqueadas";
      menuNotifBadge.className = "badge badge-error";
    } else {
      menuNotifBadge.textContent = "Activar";
      menuNotifBadge.className = "badge badge-project";
    }
  }

  function hideToastBanner() {
    if (toastHideTimer) {
      clearTimeout(toastHideTimer);
      toastHideTimer = null;
    }
    if (toastBanner) toastBanner.classList.add("hidden");
    toastTargetConv = null;
  }

  function showToastBanner(message, conv = null) {
    if (!toastBanner || !toastMessage) return;
    if (toastHideTimer) clearTimeout(toastHideTimer);
    toastTargetConv = conv && conv.id ? conv : null;
    toastMessage.textContent = message;
    if (btnToastOpen) {
      btnToastOpen.classList.toggle("hidden", !toastTargetConv);
    }
    toastBanner.classList.remove("hidden");
    toastHideTimer = setTimeout(hideToastBanner, 8500);
  }

  if (btnToastClose) {
    btnToastClose.addEventListener("click", hideToastBanner);
  }
  if (btnToastOpen) {
    btnToastOpen.addEventListener("click", () => {
      const target = toastTargetConv;
      hideToastBanner();
      if (target) openConversationItem(target);
    });
  }

  if (navNotifications) {
    navNotifications.addEventListener("click", async () => {
      if (!("Notification" in window)) {
        closeDrawer();
        showToastBanner("Este navegador no soporta notificaciones del sistema.");
        return;
      }
      if (Notification.permission === "denied") {
        closeDrawer();
        showToastBanner("Permiso de notificaciones bloqueado en los ajustes del navegador.");
        return;
      }
      const perm = Notification.permission === "granted"
        ? "granted"
        : await Notification.requestPermission().catch(() => "default");
      syncNotificationsUi();
      closeDrawer();
      if (perm === "granted") {
        showToastBanner("Notificaciones activadas: te avisaremos al terminar cada tarea.");
      }
    });
  }

  function markRecentlyNotified(convId) {
    if (!convId) return;
    recentlyNotifiedAt.set(convId, Date.now());
  }

  function wasRecentlyNotified(convId) {
    if (!convId) return false;
    const ts = recentlyNotifiedAt.get(convId) || 0;
    return Date.now() - ts < 15000;
  }

  async function notifyTaskFinished(conv, opts = {}) {
    const convId = (conv && conv.id) || "";
    const title = (conv && conv.title) || "Conversación";
    const proj = (conv && conv.project_name) || "";
    const label = proj ? `${proj} · ${title}` : title;

    if (!opts.silentToast) {
      showToastBanner(`Listo: ${label}`, conv);
      playCompletionChime();
    }

    if (!("Notification" in window) || Notification.permission !== "granted") {
      return;
    }
    if (!document.hidden && convId && convId === activeConversationId) {
      return;
    }

    const notifTitle = "ALVoice · Tarea finalizada";
    const notifOpts = {
      body: label,
      icon: "/static/icons/icon-192.png",
      badge: "/static/icons/icon-192.png",
      tag: convId ? `alvoice-done-${convId}` : "alvoice-done",
      renotify: true,
      data: { conversationId: convId },
    };

    try {
      const reg = swRegistration || (navigator.serviceWorker && (await navigator.serviceWorker.getRegistration()));
      if (reg && typeof reg.showNotification === "function") {
        await reg.showNotification(notifTitle, notifOpts);
        return;
      }
      new Notification(notifTitle, notifOpts);
    } catch {}
  }

  function handleServerEvent(msg) {
    const evConvId = (msg.conversation_id || "").trim();

    if (msg.type === "execution_started") {
      if (evConvId) workingConversationIds.add(evConvId);
      const isCurrentTarget = pendingNewTurn || !activeConversationId || (evConvId && evConvId === activeConversationId);
      if (isCurrentTarget) {
        pendingNewTurn = false;
        isWorking = true;
        btnCancelTask.classList.remove("hidden");
        activeConversationId = evConvId || activeConversationId;
        activeProjectFolder = msg.project_folder || activeProjectFolder;
        updateContextPill();
        showWorkingTurn("Procesando en estación local...");
        if (voiceMode !== "dictate") {
          setVoiceUiState("working", "Ejecutando en estación local...");
        }
      }
      syncConversationsSnapshot();
      return;
    }

    if (msg.type === "execution_progress") {
      if (evConvId && activeConversationId && evConvId !== activeConversationId) {
        return;
      }
      const stepDesc = `Ejecutando ${msg.last_tool || "acción"} (paso ${msg.step_count})...`;
      showWorkingTurn(stepDesc);
      if (voiceMode !== "dictate") {
        setVoiceUiState("working", stepDesc);
      }
      return;
    }

    if (msg.type === "execution_completed") {
      if (evConvId) {
        workingConversationIds.delete(evConvId);
        markRecentlyNotified(evConvId);
        wsHandledCompletionAt.set(evConvId, Date.now());
      }
      const isCurrent = !evConvId || evConvId === activeConversationId;
      if (isCurrent) {
        isWorking = false;
        btnCancelTask.classList.add("hidden");
        activeConversationId = evConvId || activeConversationId;
        activeConversationTitle = msg.conversation_title || activeConversationTitle;
        activeProjectFolder = msg.project_folder || activeProjectFolder;
        updateContextPill();

        appendAssistantTurn(msg.final_result || "Tarea completada.", msg.files_affected || []);
        if (continuousMode) {
          speakResponse(msg.spoken_summary || "Listo.");
        } else if (voiceMode !== "dictate") {
          setVoiceUiState("idle");
        }
        if (document.hidden) {
          notifyTaskFinished(
            { id: evConvId, title: activeConversationTitle || "Conversación", project_name: activeProjectFolder },
            { silentToast: true }
          );
        }
        // Sync live signature silently so background sync doesn't re-render or double-speak
        refreshActiveConversation({ initialLoad: true, silentRender: true });
      } else {
        notifyTaskFinished({
          id: evConvId,
          title: msg.conversation_title || "Conversación",
          project_name: msg.project_folder || "",
        });
      }
      syncConversationsSnapshot();
      return;
    }

    if (msg.type === "execution_cancelled") {
      if (evConvId) {
        workingConversationIds.delete(evConvId);
        markRecentlyNotified(evConvId);
      }
      if (!evConvId || evConvId === activeConversationId) {
        isWorking = false;
        btnCancelTask.classList.add("hidden");
        appendAssistantTurn("*Ejecución detenida.*");
        if (continuousMode) {
          speakResponse("Detenido.");
        } else if (voiceMode !== "dictate") {
          setVoiceUiState("idle");
        }
      }
      syncConversationsSnapshot();
      return;
    }

    if (msg.type === "execution_error") {
      if (evConvId) {
        workingConversationIds.delete(evConvId);
        markRecentlyNotified(evConvId);
      }
      if (!evConvId || evConvId === activeConversationId) {
        isWorking = false;
        btnCancelTask.classList.add("hidden");
        appendAssistantTurn(`**No se pudo completar la operación:** ${msg.error || "Error de comunicación."}`);
        if (continuousMode) {
          speakResponse("Ocurrió un inconveniente al comunicar con la estación.");
        } else if (voiceMode !== "dictate") {
          setVoiceUiState("idle");
        }
      } else {
        showToastBanner(`Error en conversación: ${msg.error || "No se pudo completar."}`);
      }
      syncConversationsSnapshot();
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
      showWorkingTurn("Reconectando con el servidor...");
      return;
    }

    stopActiveAudioOutput();
    isSpeaking = false;
    pendingNewTurn = !activeConversationId;

    switchMainView("voice");
    appendUserTurn(clean);
    showWorkingTurn("Enviando a la estación...");

    ws.send(
      JSON.stringify({
        action: "utterance",
        prompt: clean,
        conversation_id: activeConversationId,
        project_folder: activeProjectFolder,
        model: activeConversationId ? "" : selectedNewChatModel,
        voice_reply: continuousMode,
      })
    );
  }

  function sendCancel() {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ action: "cancel", conversation_id: activeConversationId }));
    }
  }

  btnCancelTask.addEventListener("click", sendCancel);

  btnNewChat.addEventListener("click", () => {
    activeConversationId = "";
    activeConversationTitle = "";
    activeConvSignature = "";
    activeConvUpdatedAt = "";
    if (activeConvLiveTimer) {
      clearTimeout(activeConvLiveTimer);
      activeConvLiveTimer = null;
    }
    pendingNewTurn = false;
    isWorking = false;
    btnCancelTask.classList.add("hidden");
    clearWorkingTurn();
    messagesList.innerHTML = "";
    syncEmptyStateVisibility();
    updateContextPill();
    switchMainView("voice");
  });

  function clearRestartTimer() {
    if (restartTimer) {
      clearTimeout(restartTimer);
      restartTimer = null;
    }
  }

  function clearSpeechWatchdog() {
    if (speechWatchdogTimer) {
      clearTimeout(speechWatchdogTimer);
      speechWatchdogTimer = null;
    }
  }

  function stopActiveAudioOutput() {
    clearSpeechWatchdog();
    if (ttsAbortController) {
      try { ttsAbortController.abort(); } catch {}
      ttsAbortController = null;
    }
    try {
      ttsAudio.onended = null;
      ttsAudio.onerror = null;
      ttsAudio.pause();
      ttsAudio.removeAttribute("src");
    } catch {}
    if (ttsObjectUrl) {
      try { URL.revokeObjectURL(ttsObjectUrl); } catch {}
      ttsObjectUrl = "";
    }
    if (window.speechSynthesis && (window.speechSynthesis.speaking || window.speechSynthesis.pending)) {
      window.speechSynthesis.cancel();
    }
  }

  function unlockSpeechSynthesis() {
    if (speechUnlocked) return;
    speechUnlocked = true;
    try {
      if ("speechSynthesis" in window) {
        const probe = new SpeechSynthesisUtterance("");
        probe.volume = 0;
        window.speechSynthesis.speak(probe);
      }
    } catch {}
    try {
      ttsAudio.muted = true;
      ttsAudio.src = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=";
      const p = ttsAudio.play();
      if (p && typeof p.then === "function") {
        p.then(() => {
          ttsAudio.pause();
          ttsAudio.muted = false;
        }).catch(() => {
          ttsAudio.muted = false;
        });
      } else {
        ttsAudio.muted = false;
      }
    } catch {
      ttsAudio.muted = false;
    }
  }

  function pickBestSpanishVoice() {
    if (!("speechSynthesis" in window)) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    const esVoices = voices.filter((v) => /^es([-_]|$)/i.test(v.lang || ""));
    if (!esVoices.length) return null;

    const scoreVoice = (v) => {
      const name = `${v.name || ""} ${v.voiceURI || ""}`;
      const lang = v.lang || "";
      let s = 0;
      if (/natural|neural|online/i.test(name)) s += 40;
      if (/salome|gonzalo|dalia|jorge/i.test(name)) s += 25;
      if (/google|paulina|m[oó]nica|enhanced|premium/i.test(name)) s += 18;
      if (/es[-_]CO/i.test(lang)) s += 12;
      else if (/es[-_](MX|419|US)/i.test(lang)) s += 8;
      if (!v.localService) s += 5;
      return s;
    };

    return esVoices.slice().sort((a, b) => scoreVoice(b) - scoreVoice(a))[0] || null;
  }

  function startRecognitionNow() {
    if (voiceMode === "off" || isSpeaking || isRecognitionActive || (voiceMode === "continuous" && isMicMuted)) {
      return false;
    }
    recognition = initSpeechRecognition();
    if (!recognition) return false;
    recognition.lang = langFallbacks[langFallbackIndex] || "";
    recognition.continuous = !isMobileDevice;
    try {
      recognition.start();
      return true;
    } catch (err) {
      if (err && err.name === "InvalidStateError") {
        return true;
      }
      return false;
    }
  }

  // Natural Neural TTS (progressive HTTP audio streaming + browser fallback) + Auto-Resume Continuous Listening
  function speakResponse(text) {
    const cleanText = (text || "").trim();
    stopActiveAudioOutput();
    if (!cleanText || voiceMode !== "continuous") {
      resumeListeningIfContinuous();
      return;
    }

    clearRestartTimer();
    isSpeaking = true;
    if (recognition && isRecognitionActive) {
      try { recognition.stop(); } catch {}
    }

    setVoiceUiState("speaking", `Respondiendo: "${cleanText}"`);
    let settled = false;
    const finishSpeaking = () => {
      if (settled) return;
      settled = true;
      stopActiveAudioOutput();
      isSpeaking = false;
      resumeListeningIfContinuous();
    };

    const speakWithBrowserFallback = () => {
      if (settled || !isSpeaking) return;
      if (!("speechSynthesis" in window)) {
        finishSpeaking();
        return;
      }
      const utter = new SpeechSynthesisUtterance(cleanText);
      const preferredVoice = pickBestSpanishVoice();
      if (preferredVoice) {
        utter.voice = preferredVoice;
        utter.lang = preferredVoice.lang || "es-CO";
      } else {
        utter.lang = "es-CO";
      }
      utter.rate = 1.1;
      utter.onend = finishSpeaking;
      utter.onerror = finishSpeaking;

      const watchdogMs = Math.max(4000, Math.min(22000, cleanText.length * 90));
      speechWatchdogTimer = setTimeout(finishSpeaking, watchdogMs);

      try {
        if (window.speechSynthesis.paused) window.speechSynthesis.resume();
        window.speechSynthesis.speak(utter);
      } catch {
        finishSpeaking();
      }
    };

    try {
      const streamUrl = `/api/voice/tts?text=${encodeURIComponent(cleanText.slice(0, 600))}&_ts=${Date.now()}`;
      ttsAudio.muted = false;
      ttsAudio.src = streamUrl;
      ttsAudio.onended = finishSpeaking;
      ttsAudio.onerror = () => speakWithBrowserFallback();

      speechWatchdogTimer = setTimeout(finishSpeaking, 24000);
      const playPromise = ttsAudio.play();
      if (playPromise && typeof playPromise.catch === "function") {
        playPromise.catch(() => speakWithBrowserFallback());
      }
    } catch {
      speakWithBrowserFallback();
    }
  }

  function resumeListeningIfContinuous() {
    if (voiceMode !== "continuous") {
      setVoiceUiState(isWorking ? "working" : "idle");
      return;
    }
    if (isMicMuted) {
      setVoiceUiState("muted", "Micrófono silenciado · Escucha activa en pausa");
      return;
    }
    setVoiceUiState("listening", "Escuchando continuamente...");
    startRecognitionNow();
  }

  async function startAcousticVisualizer() {
    if (
      visualizerBlocked ||
      voiceMode !== "continuous" ||
      micStream ||
      !navigator.mediaDevices ||
      !navigator.mediaDevices.getUserMedia
    ) {
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      if (voiceMode !== "continuous" || visualizerBlocked) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      micStream = stream;
      audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const source = audioCtx.createMediaStreamSource(micStream);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      micHalo.classList.remove("is-passive-pulse");

      const tick = () => {
        if (voiceMode !== "continuous" || !micStream) return;
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) sum += dataArray[i];
        const avg = sum / dataArray.length / 255;
        const scale = (1 + avg * 0.65).toFixed(3);
        micHalo.style.setProperty("--mic-scale", scale);
        rafId = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      visualizerBlocked = true;
      if (voiceMode === "continuous") micHalo.classList.add("is-passive-pulse");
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
    micHalo.style.setProperty("--mic-scale", "1");
  }

  function initSpeechRecognition() {
    if (!SpeechRecognition) return null;
    if (recognition) return recognition;
    const rec = new SpeechRecognition();
    rec.lang = langFallbacks[langFallbackIndex] || "";
    rec.continuous = voiceMode === "continuous" && !isMobileDevice;
    rec.interimResults = true;
    rec.maxAlternatives = 1;

    rec.onstart = () => {
      isRecognitionActive = true;
      networkErrorCount = 0;
      if (voiceMode === "continuous" && !visualizerBlocked && !micStream) {
        startAcousticVisualizer();
      }
    };

    rec.onresult = (event) => {
      if (isSpeaking || voiceMode === "off" || (voiceMode === "continuous" && isMicMuted)) return;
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

      if (voiceMode === "dictate") {
        dictateInterim = interim.trim();
        if (finalChunk.trim()) {
          dictateBuffer = `${dictateBuffer} ${finalChunk.trim()}`.trim();
          dictateInterim = "";
        }
        const preview = `${dictateBuffer} ${dictateInterim}`.trim();
        voiceLiveText.textContent = preview
          ? `Audio: "${preview}"`
          : "Grabando audio... toca el botón rojo para enviar.";
        return;
      }

      if (interim.trim()) {
        voiceLiveText.textContent = `Escuchando: "${interim.trim()}..."`;
      }
      const cleanFinal = finalChunk.trim();
      if (cleanFinal) {
        const now = Date.now();
        if (cleanFinal === lastDispatchedPrompt && now - lastDispatchedAt < 1800) {
          return;
        }
        lastDispatchedPrompt = cleanFinal;
        lastDispatchedAt = now;
        voiceLiveText.textContent = "Escuchando continuamente...";
        dispatchPrompt(cleanFinal);
      }
    };

    rec.onend = () => {
      isRecognitionActive = false;
      if (pendingStartMode) {
        const nextMode = pendingStartMode;
        pendingStartMode = "";
        startVoiceMode(nextMode);
        return;
      }

      if (voiceMode === "dictate") {
        if (dictateInterim) {
          dictateBuffer = `${dictateBuffer} ${dictateInterim}`.trim();
          dictateInterim = "";
        }
        clearRestartTimer();
        restartTimer = setTimeout(() => {
          restartTimer = null;
          startRecognitionNow();
        }, isMobileDevice ? 150 : 120);
        return;
      }

      if (voiceMode === "continuous" && !isSpeaking && !isMicMuted) {
        clearRestartTimer();
        restartTimer = setTimeout(() => {
          restartTimer = null;
          startRecognitionNow();
        }, isMobileDevice ? 150 : 120);
      }
    };

    rec.onerror = (ev) => {
      const err = ev.error || "";
      if (err === "not-allowed" || err === "service-not-allowed") {
        stopContinuousVoice();
        voiceLiveBar.classList.remove("hidden");
        voiceLiveText.textContent = "Permiso de micrófono o dictado bloqueado en el navegador.";
        return;
      }
      if (err === "audio-capture") {
        if (!visualizerBlocked && micStream) {
          visualizerBlocked = true;
          stopAcousticVisualizer();
          micHalo.classList.add("is-passive-pulse");
          return;
        }
        stopContinuousVoice();
        voiceLiveBar.classList.remove("hidden");
        voiceLiveText.textContent = "No se pudo capturar el micrófono (verifica permisos o si otra app lo usa).";
        return;
      }
      if (err === "language-not-supported") {
        if (langFallbackIndex < langFallbacks.length - 1) {
          langFallbackIndex += 1;
          return;
        }
        stopContinuousVoice();
        voiceLiveBar.classList.remove("hidden");
        voiceLiveText.textContent = "El idioma español no está habilitado en el reconocimiento de voz.";
        return;
      }
      if (err === "network") {
        networkErrorCount += 1;
        if (networkErrorCount >= 2 || voiceMode === "dictate") {
          stopContinuousVoice();
          voiceLiveBar.classList.remove("hidden");
          voiceLiveText.textContent = "El reconocimiento de voz falló por red o bloqueo del navegador (prueba Chrome/Safari oficial).";
        }
      }
    };
    return rec;
  }

  async function acquireWakeLock() {
    if (!("wakeLock" in navigator) || wakeLockSentinel) return;
    try {
      wakeLockSentinel = await navigator.wakeLock.request("screen");
      wakeLockSentinel.addEventListener("release", () => {
        wakeLockSentinel = null;
      });
    } catch {}
  }

  async function releaseWakeLock() {
    if (!wakeLockSentinel) return;
    try {
      await wakeLockSentinel.release();
    } catch {}
    wakeLockSentinel = null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && continuousMode) {
      acquireWakeLock();
    }
  });

  function startVoiceMode(mode) {
    if (!window.isSecureContext) {
      voiceLiveBar.classList.remove("hidden");
      voiceLiveText.textContent = "El navegador exige HTTPS para usar el micrófono.";
      manualInput.focus();
      return;
    }
    if (!SpeechRecognition) {
      voiceLiveBar.classList.remove("hidden");
      voiceLiveText.textContent = "Este navegador no soporta voz web; en Android usa Chrome y en iPhone usa Safari.";
      manualInput.focus();
      return;
    }

    if (isRecognitionActive) {
      pendingStartMode = mode;
      stopContinuousVoice();
      return;
    }

    unlockSpeechSynthesis();
    stopActiveAudioOutput();
    clearRestartTimer();
    isSpeaking = false;
    isMicMuted = false;
    networkErrorCount = 0;
    dictateBuffer = "";
    dictateInterim = "";

    voiceMode = mode;
    continuousMode = mode === "continuous";

    if (mode === "dictate") {
      setVoiceUiState("dictating", "Grabando audio... toca el botón rojo para enviar.");
    } else {
      setVoiceUiState("listening", "Escuchando continuamente...");
      acquireWakeLock();
      scheduleActiveConversationLivePoll();
    }

    if (!startRecognitionNow()) {
      stopContinuousVoice();
      voiceLiveBar.classList.remove("hidden");
      voiceLiveText.textContent = "No fue posible iniciar el micrófono en este navegador.";
    }
  }

  function stopContinuousVoice() {
    voiceMode = "off";
    continuousMode = false;
    isSpeaking = false;
    isMicMuted = false;
    dictateBuffer = "";
    dictateInterim = "";
    clearRestartTimer();
    stopActiveAudioOutput();
    if (recognition && isRecognitionActive) {
      try { recognition.stop(); } catch {}
    }
    isRecognitionActive = false;
    stopAcousticVisualizer();
    releaseWakeLock();
    setVoiceUiState(isWorking ? "working" : "idle");
  }

  if (btnDictateAudio) {
    btnDictateAudio.addEventListener("click", () => {
      if (voiceMode === "dictate") {
        const pending = `${dictateBuffer} ${dictateInterim}`.trim();
        stopContinuousVoice();
        if (pending) {
          dispatchPrompt(pending);
        } else {
          voiceLiveBar.classList.remove("hidden");
          voiceLiveText.textContent = "No se detectó texto para enviar.";
        }
        return;
      }
      startVoiceMode("dictate");
    });
  }

  if (btnDiscardAudio) {
    btnDiscardAudio.addEventListener("click", () => {
      if (voiceMode === "dictate") {
        stopContinuousVoice();
      }
    });
  }

  if (btnMuteMic) {
    btnMuteMic.addEventListener("click", () => {
      if (voiceMode !== "continuous") return;
      isMicMuted = !isMicMuted;
      if (isMicMuted) {
        clearRestartTimer();
        if (recognition && isRecognitionActive) {
          try { recognition.stop(); } catch {}
        }
        stopAcousticVisualizer();
        if (!isSpeaking) {
          setVoiceUiState("muted", "Micrófono silenciado · Escucha activa en pausa");
        } else {
          setVoiceUiState("speaking");
        }
      } else {
        if (!isSpeaking) {
          resumeListeningIfContinuous();
        } else {
          setVoiceUiState("speaking");
        }
      }
    });
  }

  btnVoiceToggle.addEventListener("click", () => {
    if (isSpeaking) {
      stopActiveAudioOutput();
      isSpeaking = false;
      resumeListeningIfContinuous();
      return;
    }
    if (voiceMode === "continuous") {
      stopContinuousVoice();
    } else {
      startVoiceMode("continuous");
    }
  });

  // Workstation Tunnel Health Polling
  async function refreshWorkstationStatus() {
    try {
      const resp = await fetch("/api/workspace/status");
      if (resp.status === 401) {
        window.location.replace("/login");
        return;
      }
      const data = await resp.json();
      sshAlertDot.classList.toggle("hidden", Boolean(data.has_authorized_keys));
      if (data.online) {
        tunnelDot.className = "status-dot online";
        tunnelLabel.textContent = `Estación en línea · ${data.latency_ms} ms`;
      } else if (!data.has_authorized_keys) {
        tunnelDot.className = "status-dot offline";
        tunnelLabel.textContent = "Pendiente autorizar llave SSH";
      } else {
        tunnelDot.className = "status-dot offline";
        tunnelLabel.textContent = "Estación desconectada";
      }
    } catch {
      tunnelDot.className = "status-dot offline";
      tunnelLabel.textContent = "Sin conexión al servidor";
    }
  }

  // Context Picker Sheet & Real-Time Open Conversation Sync
  function computeConversationSignatures(detail) {
    const msgs = Array.isArray(detail.messages) ? detail.messages : [];
    const last = msgs.length ? msgs[msgs.length - 1] : null;
    const lastText = (last && last.text) || "";
    const finalText = detail.final_result || "";
    const fullSig = `${msgs.length}:${(last && last.role) || ""}:${lastText.length}:${lastText.slice(-32)}:${finalText.length}`;

    const assistantMsgs = msgs.filter((m) => m && m.role !== "user");
    const lastAsst = assistantMsgs.length ? assistantMsgs[assistantMsgs.length - 1] : null;
    const asstText = (lastAsst && lastAsst.text) || finalText;
    const assistantSig = asstText ? `${assistantMsgs.length}:${asstText.length}:${asstText.slice(-40)}` : "";
    return { fullSig, assistantSig };
  }

  function scheduleActiveConversationLivePoll() {
    if (activeConvLiveTimer) {
      clearTimeout(activeConvLiveTimer);
      activeConvLiveTimer = null;
    }
    if (!activeConversationId) return;

    const externallyRunning = isWorking && !workingConversationIds.has(activeConversationId);
    const delayMs = externallyRunning ? 2200 : continuousMode ? 4200 : 8000;

    activeConvLiveTimer = setTimeout(() => {
      if (!activeConversationId) return;
      if (document.visibilityState === "visible" || continuousMode) {
        refreshActiveConversation({ initialLoad: false, allowAutoSpeak: true });
      } else {
        scheduleActiveConversationLivePoll();
      }
    }, delayMs);
  }

  async function refreshActiveConversation(opts = {}) {
    const targetId = activeConversationId;
    if (!targetId) return;

    try {
      const detailResp = await fetch(`/api/workspace/conversations/${encodeURIComponent(targetId)}`);
      if (!detailResp.ok || targetId !== activeConversationId) {
        scheduleActiveConversationLivePoll();
        return;
      }
      const detail = await detailResp.json();
      if (targetId !== activeConversationId) return;

      activeConversationTitle = detail.title || activeConversationTitle;
      activeProjectFolder = detail.project_name || activeProjectFolder;
      activeConvUpdatedAt = detail.updated_at || activeConvUpdatedAt;

      const stillRunning = detail.run_state === "RUN_STATE_RUNNING" || workingConversationIds.has(targetId);
      isWorking = stillRunning;
      btnCancelTask.classList.toggle("hidden", !stillRunning);
      updateContextPill();

      const { fullSig, assistantSig } = computeConversationSignatures(detail);

      if (opts.silentRender) {
        activeConvSignature = fullSig;
        if (assistantSig) lastSpokenSigByConv.set(targetId, assistantSig);
        scheduleActiveConversationLivePoll();
        return;
      }

      const wasNearBottom =
        chatStream.scrollHeight - chatStream.scrollTop - chatStream.clientHeight < 130;
      const savedScrollTop = chatStream.scrollTop;

      if (opts.initialLoad || fullSig !== activeConvSignature) {
        activeConvSignature = fullSig;
        renderFullConversationHistory(detail.messages || [], detail.final_result || "");
        if (!opts.initialLoad && !wasNearBottom) {
          requestAnimationFrame(() => {
            chatStream.scrollTop = savedScrollTop;
          });
        }
      }

      if (stillRunning) {
        const stepLabel = detail.last_tool
          ? `Ejecutando ${detail.last_tool} (paso ${detail.step_count || 1})...`
          : "Ejecutando en estación local...";
        showWorkingTurn(stepLabel);
      } else {
        clearWorkingTurn();
      }

      if (opts.initialLoad) {
        lastSpokenSigByConv.set(targetId, assistantSig);
      } else if (opts.allowAutoSpeak && !stillRunning && assistantSig) {
        const prevSpoken = lastSpokenSigByConv.get(targetId) || "";
        const wsRecent = Date.now() - (wsHandledCompletionAt.get(targetId) || 0) < 10000;
        if (assistantSig !== prevSpoken) {
          lastSpokenSigByConv.set(targetId, assistantSig);
          if (continuousMode && !wsRecent && detail.spoken_summary) {
            speakResponse(detail.spoken_summary);
          }
        }
      }
    } catch {
      if (opts.initialLoad) {
        clearWorkingTurn();
        syncEmptyStateVisibility();
      }
    }
    scheduleActiveConversationLivePoll();
  }

  async function manualRefreshWorkspace() {
    if (isRefreshingWorkspace) return;
    isRefreshingWorkspace = true;
    if (btnRefreshChat) btnRefreshChat.classList.add("is-spinning");
    try {
      await Promise.all([
        refreshWorkstationStatus(),
        syncConversationsSnapshot(),
        activeConversationId
          ? refreshActiveConversation({ initialLoad: false, allowAutoSpeak: true })
          : Promise.resolve(),
      ]);
    } finally {
      isRefreshingWorkspace = false;
      if (btnRefreshChat) btnRefreshChat.classList.remove("is-spinning");
    }
  }

  if (btnRefreshChat) {
    btnRefreshChat.addEventListener("click", manualRefreshWorkspace);
  }

  // Mobile Pull-to-Refresh Gesture on Chat Stream
  let pullStartY = 0;
  let pullStartX = 0;
  let isPullingTop = false;
  let pullArmed = false;

  if (chatStream) {
    chatStream.addEventListener(
      "touchstart",
      (ev) => {
        if (chatStream.scrollTop <= 2 && ev.touches.length === 1 && !isRefreshingWorkspace) {
          pullStartY = ev.touches[0].clientY;
          pullStartX = ev.touches[0].clientX;
          isPullingTop = true;
          pullArmed = false;
        } else {
          isPullingTop = false;
        }
      },
      { passive: true }
    );

    chatStream.addEventListener(
      "touchmove",
      (ev) => {
        if (!isPullingTop || ev.touches.length !== 1) return;
        if (chatStream.scrollTop > 2) {
          isPullingTop = false;
          if (pullRefreshIndicator) pullRefreshIndicator.classList.add("hidden");
          return;
        }
        const dy = ev.touches[0].clientY - pullStartY;
        const dx = ev.touches[0].clientX - pullStartX;
        if (dy > 20 && dy > Math.abs(dx) * 1.3) {
          pullArmed = dy >= 72;
          if (pullRefreshIndicator && pullRefreshText) {
            pullRefreshText.textContent = pullArmed
              ? "Suelta para actualizar"
              : "Desliza hacia abajo para actualizar";
            pullRefreshIndicator.classList.remove("hidden");
          }
        }
      },
      { passive: true }
    );

    const finishPullGesture = async () => {
      if (!isPullingTop) return;
      isPullingTop = false;
      if (pullArmed) {
        pullArmed = false;
        if (pullRefreshIndicator && pullRefreshText) {
          pullRefreshText.textContent = "Actualizando...";
          pullRefreshIndicator.classList.remove("hidden");
        }
        await manualRefreshWorkspace();
      }
      if (pullRefreshIndicator) {
        pullRefreshIndicator.classList.add("hidden");
      }
    };

    chatStream.addEventListener("touchend", finishPullGesture, { passive: true });
    chatStream.addEventListener("touchcancel", finishPullGesture, { passive: true });
  }

  async function openConversationItem(c) {
    const targetId = typeof c === "string" ? c : c.id;
    if (!targetId) return;
    const convObj =
      (typeof c === "object" && c) ||
      cachedConversations.find((item) => item.id === targetId) || { id: targetId, title: "Conversación" };

    pendingNewTurn = false;
    activeConversationId = convObj.id;
    activeConversationTitle = convObj.title || activeConversationTitle;
    activeProjectFolder = convObj.project_name || "";
    activeConvSignature = "";
    activeConvUpdatedAt = convObj.updated_at || "";
    const runningNow = convObj.run_state === "RUN_STATE_RUNNING" || workingConversationIds.has(convObj.id);
    isWorking = runningNow;
    btnCancelTask.classList.toggle("hidden", !runningNow);
    updateContextPill();
    contextModal.classList.add("hidden");
    switchMainView("voice");
    messagesList.innerHTML = "";
    showWorkingTurn("Cargando conversación...");

    await refreshActiveConversation({ initialLoad: true, allowAutoSpeak: false });
  }

  function renderEmptyFavorites() {
    if (!emptyFavorites) return;
    const running = cachedConversations.filter((c) => c.run_state === "RUN_STATE_RUNNING");
    const favs = cachedConversations.filter(
      (c) => c.run_state !== "RUN_STATE_RUNNING" && (c.starred || c.pinned)
    );
    emptyFavorites.innerHTML = "";
    if (!running.length && !favs.length) {
      emptyFavorites.classList.add("hidden");
      return;
    }

    if (running.length) {
      const runLabel = document.createElement("div");
      runLabel.className = "empty-favorites-label";
      runLabel.textContent = "En ejecución";
      const runList = document.createElement("div");
      runList.className = "empty-favorites-list";
      running.slice(0, 4).forEach((c) => {
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = "fav-quick-pill fav-quick-pill-running";
        pill.title = c.project_name ? `${c.project_name} · ${c.title}` : c.title;
        const dot = document.createElement("span");
        dot.className = "pulse-dot running-inline-dot";
        const txt = document.createElement("span");
        txt.className = "fav-quick-pill-text";
        txt.textContent = c.title;
        pill.appendChild(dot);
        pill.appendChild(txt);
        pill.addEventListener("click", () => openConversationItem(c));
        runList.appendChild(pill);
      });
      emptyFavorites.appendChild(runLabel);
      emptyFavorites.appendChild(runList);
    }

    if (favs.length) {
      const label = document.createElement("div");
      label.className = "empty-favorites-label";
      label.textContent = "Favoritas";
      const list = document.createElement("div");
      list.className = "empty-favorites-list";

      favs.slice(0, 6).forEach((c) => {
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = "fav-quick-pill";
        pill.title = c.project_name ? `${c.project_name} · ${c.title}` : c.title;

        const star = document.createElement("span");
        star.className = "fav-quick-pill-star";
        star.textContent = "★";
        const txt = document.createElement("span");
        txt.className = "fav-quick-pill-text";
        txt.textContent = c.title;

        pill.appendChild(star);
        pill.appendChild(txt);
        pill.addEventListener("click", () => openConversationItem(c));
        list.appendChild(pill);
      });

      emptyFavorites.appendChild(label);
      emptyFavorites.appendChild(list);
    }

    emptyFavorites.classList.remove("hidden");
  }

  function updateRunningBadgeUi(conversations) {
    if (!contextRunningBadge) return;
    const runningCount = conversations.filter((c) => c.run_state === "RUN_STATE_RUNNING").length;
    if (runningCount > 0) {
      contextRunningBadge.textContent = runningCount === 1 ? "1 activo" : `${runningCount} activos`;
      contextRunningBadge.classList.remove("hidden");
    } else {
      contextRunningBadge.classList.add("hidden");
    }
  }

  function scheduleNextConversationPoll(hasRunning) {
    if (convPollTimer) clearTimeout(convPollTimer);
    const delayMs = hasRunning ? 5000 : 20000;
    convPollTimer = setTimeout(() => {
      if (document.visibilityState === "visible" || hasRunning) {
        syncConversationsSnapshot();
      } else {
        scheduleNextConversationPoll(false);
      }
    }, delayMs);
  }

  function processConversationsSnapshot(conversations) {
    const items = Array.isArray(conversations) ? conversations : [];
    const hadSnapshot = knownRunStates.size > 0;

    items.forEach((c) => {
      const prevState = knownRunStates.get(c.id);
      const currState = c.run_state || "RUN_STATE_IDLE";
      if (hadSnapshot && prevState === "RUN_STATE_RUNNING" && currState !== "RUN_STATE_RUNNING") {
        if (!wasRecentlyNotified(c.id)) {
          markRecentlyNotified(c.id);
          notifyTaskFinished(c);
        }
      }
      knownRunStates.set(c.id, currState);
    });

    cachedConversations = items;
    updateRunningBadgeUi(items);
    renderEmptyFavorites();
    if (contextModal && !contextModal.classList.contains("hidden") && sheetMode === "conversations") {
      renderSheetItems();
    }

    if (activeConversationId) {
      const openSnap = items.find((c) => c.id === activeConversationId);
      if (
        openSnap &&
        ((openSnap.updated_at && openSnap.updated_at !== activeConvUpdatedAt) ||
          (openSnap.run_state === "RUN_STATE_RUNNING") !== isWorking)
      ) {
        refreshActiveConversation({ initialLoad: false, allowAutoSpeak: true });
      }
    }

    const anyRunning = items.some((c) => c.run_state === "RUN_STATE_RUNNING") || workingConversationIds.size > 0;
    scheduleNextConversationPoll(anyRunning);
  }

  async function syncConversationsSnapshot() {
    try {
      const resp = await fetch("/api/workspace/conversations?limit=50");
      if (!resp.ok) {
        scheduleNextConversationPoll(workingConversationIds.size > 0);
        return;
      }
      const cData = await resp.json();
      processConversationsSnapshot(cData.conversations || []);
    } catch {
      scheduleNextConversationPoll(workingConversationIds.size > 0);
    }
  }

  async function toggleConversationFavorite(conv) {
    const prevStarred = Boolean(conv.starred);
    const prevPinned = Boolean(conv.pinned);
    const nextStarred = !prevStarred;
    conv.starred = nextStarred;
    if (!nextStarred) {
      conv.pinned = false;
    }
    renderEmptyFavorites();
    renderSheetItems();

    try {
      const resp = await fetch(`/api/workspace/conversations/${encodeURIComponent(conv.id)}/annotations`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
        body: JSON.stringify({ starred: nextStarred, pinned: nextStarred ? true : false }),
      });
      if (!resp.ok) throw new Error("Failed");
      const data = await resp.json();
      conv.starred = Boolean(data.starred);
      conv.pinned = Boolean(data.pinned);
    } catch {
      conv.starred = prevStarred;
      conv.pinned = prevPinned;
    }
    renderEmptyFavorites();
    renderSheetItems();
  }

  function appendConversationRow(c) {
    const row = document.createElement("div");
    row.className = "sheet-item-row";

    const isRunning = c.run_state === "RUN_STATE_RUNNING";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = isRunning ? "sheet-item sheet-item-main sheet-item-running" : "sheet-item sheet-item-main";

    const titleRow = document.createElement("div");
    titleRow.className = "sheet-item-title-row";
    if (isRunning) {
      const dot = document.createElement("span");
      dot.className = "pulse-dot running-inline-dot";
      titleRow.appendChild(dot);
    }
    const title = document.createElement("div");
    title.className = "sheet-item-title";
    title.textContent = c.title;
    titleRow.appendChild(title);

    const sub = document.createElement("div");
    sub.className = "sheet-item-sub";
    sub.textContent = `${c.project_name || "General"} · ${isRunning ? "En ejecución ahora" : "Disponible"}`;
    btn.appendChild(titleRow);
    btn.appendChild(sub);
    btn.addEventListener("click", () => openConversationItem(c));

    const isFav = Boolean(c.starred || c.pinned);
    const starBtn = document.createElement("button");
    starBtn.type = "button";
    starBtn.className = isFav ? "fav-star-btn is-starred" : "fav-star-btn";
    starBtn.setAttribute("aria-pressed", isFav ? "true" : "false");
    starBtn.title = isFav ? "Quitar de favoritas" : "Marcar como favorita";
    starBtn.textContent = isFav ? "★" : "☆";
    starBtn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      toggleConversationFavorite(c);
    });

    row.appendChild(btn);
    row.appendChild(starBtn);
    sheetList.appendChild(row);
  }

  async function openContextModal() {
    contextModal.classList.remove("hidden");
    sheetSearch.value = "";
    if (!cachedConversations.length && !cachedProjects.length) {
      sheetList.textContent = "Consultando estación local...";
    } else {
      renderSheetItems();
    }
    try {
      const [convResp, projResp] = await Promise.all([
        fetch("/api/workspace/conversations?limit=50"),
        fetch("/api/workspace/projects"),
      ]);
      if (convResp.ok) {
        const cData = await convResp.json();
        processConversationsSnapshot(cData.conversations || []);
      }
      if (projResp.ok) {
        const pData = await projResp.json();
        cachedProjects = pData.projects || [];
      }
      renderSheetItems();
    } catch {
      if (!cachedConversations.length) {
        sheetList.textContent = "No fue posible consultar la estación local.";
      }
    }
  }

  function renderSheetItems() {
    const q = sheetSearch.value.trim().toLowerCase();
    sheetList.innerHTML = "";

    const showGeneralOption = !q || "nueva conversacion sin proyecto general libre".includes(q);
    if (showGeneralOption) {
      const freeBtn = document.createElement("button");
      freeBtn.type = "button";
      freeBtn.className = "sheet-item sheet-item-general";
      const freeTitle = document.createElement("div");
      freeTitle.className = "sheet-item-title";
      freeTitle.textContent = "+ Nueva conversación sin proyecto";
      const freeSub = document.createElement("div");
      freeSub.className = "sheet-item-sub";
      freeSub.textContent = "Chat general en tu PC sin vincular a ninguna carpeta";
      freeBtn.appendChild(freeTitle);
      freeBtn.appendChild(freeSub);
      freeBtn.addEventListener("click", startProjectlessNewChat);
      sheetList.appendChild(freeBtn);
    }

    if (sheetMode === "conversations") {
      const filtered = cachedConversations.filter(
        (c) =>
          !q ||
          (c.title || "").toLowerCase().includes(q) ||
          (c.project_name || "").toLowerCase().includes(q)
      );
      if (!filtered.length && !showGeneralOption) {
        sheetList.textContent = "No hay conversaciones que coincidan.";
        return;
      }
      const running = filtered.filter((c) => c.run_state === "RUN_STATE_RUNNING");
      const favorites = filtered.filter((c) => c.run_state !== "RUN_STATE_RUNNING" && (c.starred || c.pinned));
      const regulars = filtered.filter((c) => c.run_state !== "RUN_STATE_RUNNING" && !(c.starred || c.pinned));

      if (running.length) {
        const runHeading = document.createElement("div");
        runHeading.className = "sheet-section-label";
        runHeading.textContent = "● En ejecución";
        sheetList.appendChild(runHeading);
        running.forEach(appendConversationRow);
      }

      if (favorites.length) {
        const favHeading = document.createElement("div");
        favHeading.className = "sheet-section-label";
        favHeading.textContent = "★ Favoritas";
        sheetList.appendChild(favHeading);
        favorites.forEach(appendConversationRow);
      }

      if (regulars.length) {
        if (running.length || favorites.length) {
          const recHeading = document.createElement("div");
          recHeading.className = "sheet-section-label";
          recHeading.textContent = "Recientes";
          sheetList.appendChild(recHeading);
        }
        regulars.forEach(appendConversationRow);
      }
    } else {
      const filtered = cachedProjects.filter((p) => !q || p.folder.toLowerCase().includes(q));
      if (!filtered.length && !showGeneralOption) {
        sheetList.textContent = "No hay proyectos que coincidan.";
        return;
      }
      filtered.forEach((p) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sheet-item";
        const title = document.createElement("div");
        title.className = "sheet-item-title";
        title.textContent = p.folder;
        const sub = document.createElement("div");
        sub.className = "sheet-item-sub";
        sub.textContent = `${(p.vcs || "").toUpperCase()}${p.branch ? " · " + p.branch : ""}`;
        btn.appendChild(title);
        btn.appendChild(sub);

        btn.addEventListener("click", () => {
          activeConversationId = "";
          activeConversationTitle = "";
          activeProjectFolder = p.folder;
          clearWorkingTurn();
          messagesList.innerHTML = "";
          syncEmptyStateVisibility();
          updateContextPill();
          contextModal.classList.add("hidden");
          switchMainView("voice");
        });
        sheetList.appendChild(btn);
      });
    }
  }

  btnOpenContext.addEventListener("click", openContextModal);
  btnEmptyPickProject.addEventListener("click", openContextModal);
  if (btnClearProject) {
    btnClearProject.addEventListener("click", startProjectlessNewChat);
  }
  btnCloseModal.addEventListener("click", () => contextModal.classList.add("hidden"));
  contextModal.addEventListener("click", (ev) => {
    if (ev.target === contextModal) contextModal.classList.add("hidden");
  });

  sheetTabConvs.addEventListener("click", () => {
    sheetMode = "conversations";
    sheetTabConvs.classList.add("active");
    sheetTabProjs.classList.remove("active");
    renderSheetItems();
  });

  sheetTabProjs.addEventListener("click", () => {
    sheetMode = "projects";
    sheetTabProjs.classList.add("active");
    sheetTabConvs.classList.remove("active");
    renderSheetItems();
  });

  sheetSearch.addEventListener("input", renderSheetItems);

  // SSH Pairing Subview Logic
  function showSshFeedback(message, isError = false) {
    sshFeedback.textContent = message;
    sshFeedback.className = isError ? "ssh-feedback ssh-feedback-error" : "ssh-feedback ssh-feedback-ok";
    sshFeedback.classList.remove("hidden");
  }

  function buildWorkstationEnvBlock(cfg) {
    return [
      "WORKSTATION_BIND_HOST=127.0.0.1",
      "WORKSTATION_BIND_PORT=19443",
      `BRIDGE_SHARED_SECRET=${cfg.bridge_shared_secret}`,
      "WORKSTATION_DAEMON_DIR=~/.gemini/antigravity/daemon",
      "WORKSTATION_PROJECTS_META_DIR=~/.gemini/config/projects",
      "WORKSTATION_REPOSITORIES_ROOT=/srv/projects",
      `REMOTE_SSH_HOST=${cfg.ssh_host}`,
      `REMOTE_SSH_PORT=${cfg.ssh_port}`,
      `REMOTE_SSH_USER=${cfg.ssh_user}`,
    ].join("\n");
  }

  async function loadSshConfiguration() {
    try {
      const resp = await fetch("/api/workspace/ssh-config");
      if (resp.status === 401) {
        window.location.replace("/login");
        return;
      }
      if (!resp.ok) return;
      const data = await resp.json();
      latestSshConfig = data;
      sshPortBadge.textContent = `Puerto ${data.ssh_port}`;
      sshEnvPreview.textContent = buildWorkstationEnvBlock(data);

      const keys = data.keys || [];
      sshKeysCount.textContent = `${keys.length} ${keys.length === 1 ? "activa" : "activas"}`;
      btnGoVoice.classList.toggle("hidden", keys.length === 0);
      sshAlertDot.classList.toggle("hidden", keys.length > 0);

      sshKeysList.innerHTML = "";
      if (!keys.length) {
        const empty = document.createElement("div");
        empty.className = "card-sub";
        empty.textContent = "Aún no hay llaves registradas.";
        sshKeysList.appendChild(empty);
        return;
      }

      keys.forEach((k) => {
        const row = document.createElement("div");
        row.className = "ssh-key-item";

        const info = document.createElement("div");
        info.className = "ssh-key-meta";

        const titleRow = document.createElement("div");
        titleRow.className = "ssh-key-title-row";
        const nameEl = document.createElement("strong");
        nameEl.textContent = k.label;
        const typeBadge = document.createElement("span");
        typeBadge.className = "badge badge-project";
        typeBadge.textContent = k.key_type;
        titleRow.appendChild(nameEl);
        titleRow.appendChild(typeBadge);

        const fpEl = document.createElement("div");
        fpEl.className = "ssh-key-fp tabular-nums";
        fpEl.textContent = k.fingerprint;

        const subEl = document.createElement("div");
        subEl.className = "ssh-key-sub";
        const dt = k.created_at ? new Date(k.created_at).toLocaleString() : "";
        subEl.textContent = `${k.created_by}${dt ? " · " + dt : ""}`;

        info.appendChild(titleRow);
        info.appendChild(fpEl);
        info.appendChild(subEl);

        const revokeBtn = document.createElement("button");
        revokeBtn.type = "button";
        revokeBtn.className = "btn btn-danger btn-sm";
        revokeBtn.textContent = "Revocar";
        revokeBtn.addEventListener("click", async () => {
          const delResp = await fetch(`/api/workspace/ssh-keys/${encodeURIComponent(k.id)}`, {
            method: "DELETE",
            headers: { "X-CSRF-Token": csrfToken },
          });
          if (delResp.ok) {
            showSshFeedback(`Llave "${k.label}" revocada.`);
            await loadSshConfiguration();
            refreshWorkstationStatus();
          }
        });

        row.appendChild(info);
        row.appendChild(revokeBtn);
        sshKeysList.appendChild(row);
      });
    } catch {
      showSshFeedback("No fue posible cargar la configuración SSH.", true);
    }
  }

  sshKeyForm.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const publicKey = sshPubkeyInput.value.trim();
    const label = sshKeyLabel.value.trim();
    if (!publicKey) return;

    btnSaveSshKey.disabled = true;
    try {
      const resp = await fetch("/api/workspace/ssh-keys", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
        body: JSON.stringify({ public_key: publicKey, label }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        showSshFeedback(data.detail || "Formato de llave pública inválido.", true);
        return;
      }
      sshPubkeyInput.value = "";
      sshKeyLabel.value = "";
      showSshFeedback(`Llave autorizada (${data.key.fingerprint}).`);
      await loadSshConfiguration();
      refreshWorkstationStatus();
    } catch {
      showSshFeedback("Error de red al guardar la llave.", true);
    } finally {
      btnSaveSshKey.disabled = false;
    }
  });

  btnCopyEnv.addEventListener("click", async () => {
    if (!latestSshConfig) return;
    try {
      await navigator.clipboard.writeText(buildWorkstationEnvBlock(latestSshConfig));
      showSshFeedback("Configuración workstation.env copiada.");
    } catch {
      showSshFeedback("Selecciona y copia manualmente el bloque.", true);
    }
  });

  btnRotateSecret.addEventListener("click", async () => {
    btnRotateSecret.disabled = true;
    try {
      const resp = await fetch("/api/workspace/rotate-bridge-secret", {
        method: "POST",
        headers: { "X-CSRF-Token": csrfToken },
      });
      if (resp.ok) {
        await loadSshConfiguration();
        showSshFeedback("Nueva clave HMAC generada. Actualiza workstation.env en tu equipo.");
      }
    } finally {
      btnRotateSecret.disabled = false;
    }
  });

  // Audit Logs Subview Logic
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
      empty.textContent = "Sin registros para los filtros seleccionados.";
      auditList.appendChild(empty);
      return;
    }

    data.items.forEach((item) => {
      const card = document.createElement("article");
      card.className = "log-card";

      const top = document.createElement("div");
      top.className = "log-card-top";

      const badges = document.createElement("div");
      badges.className = "log-badges-row";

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
      titleSpan.className = "log-title-strong";
      titleSpan.textContent = item.conversation_title || item.conversation_id;
      badges.appendChild(titleSpan);

      const metaRight = document.createElement("div");
      metaRight.className = "log-meta-right tabular-nums";
      const dt = item.finished_at ? new Date(item.finished_at).toLocaleString() : "";
      const secs = ((item.duration_ms || 0) / 1000).toFixed(1);
      metaRight.textContent = `${dt} · ${secs}s`;

      top.appendChild(badges);
      top.appendChild(metaRight);

      const promptDiv = document.createElement("div");
      promptDiv.className = "log-prompt";
      promptDiv.textContent = item.prompt_text;

      const resDiv = document.createElement("div");
      resDiv.className = "log-result msg-prose";
      renderMarkdownInto(resDiv, item.final_result);

      card.appendChild(top);
      card.appendChild(promptDiv);
      card.appendChild(resDiv);

      if (item.files_affected && item.files_affected.length) {
        const filesDiv = document.createElement("div");
        filesDiv.className = "msg-files-row";
        item.files_affected.forEach((fp) => {
          filesDiv.appendChild(createInteractiveFileChip(fp));
        });
        card.appendChild(filesDiv);
      }

      if (item.conversation_id && item.conversation_id !== "unassigned") {
        const actionsDiv = document.createElement("div");
        actionsDiv.className = "log-actions-row";
        const resumeBtn = document.createElement("button");
        resumeBtn.type = "button";
        resumeBtn.className = "btn btn-ghost btn-sm";
        resumeBtn.textContent = "Abrir en el chat";
        resumeBtn.addEventListener("click", async () => {
          activeConversationId = item.conversation_id;
          activeConversationTitle = item.conversation_title;
          activeProjectFolder = item.project_folder || "";
          updateContextPill();
          switchMainView("voice");
          const detailResp = await fetch(`/api/workspace/conversations/${encodeURIComponent(item.conversation_id)}`);
          if (detailResp.ok) {
            const detail = await detailResp.json();
            renderFullConversationHistory(detail.messages || [], detail.final_result || item.final_result);
          } else {
            renderFullConversationHistory([], item.final_result);
          }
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

  // PWA Service Worker & 1-Tap Install Flow
  function isRunningStandalone() {
    return Boolean(
      (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) ||
      window.navigator.standalone
    );
  }

  function syncPwaInstallUi() {
    const standalone = isRunningStandalone();
    const canPrompt = Boolean(deferredInstallPrompt);

    if (menuInstallBadge) {
      menuInstallBadge.textContent = standalone ? "Instalada" : canPrompt ? "1 toque" : "App";
      menuInstallBadge.className = standalone ? "badge badge-completed" : "badge badge-project";
    }
    if (installAlreadyBox && installActionArea) {
      installAlreadyBox.classList.toggle("hidden", !standalone);
      installActionArea.classList.toggle("hidden", standalone);
    }
    if (btnTriggerPwaInstall) {
      btnTriggerPwaInstall.classList.toggle("hidden", !canPrompt);
    }
  }

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
      navigator.serviceWorker
        .register("/sw.js", { scope: "/" })
        .then((reg) => {
          swRegistration = reg;
        })
        .catch(() => {});
    });
    navigator.serviceWorker.addEventListener("message", (event) => {
      const data = event.data || {};
      if (data.type === "open_conversation" && data.conversationId) {
        openConversationItem(data.conversationId);
      }
    });
  }

  window.addEventListener("beforeinstallprompt", (ev) => {
    ev.preventDefault();
    deferredInstallPrompt = ev;
    syncPwaInstallUi();
  });

  window.addEventListener("appinstalled", () => {
    deferredInstallPrompt = null;
    if (installFeedback) {
      installFeedback.textContent = "Aplicación instalada exitosamente en tu dispositivo.";
      installFeedback.classList.remove("hidden");
    }
    syncPwaInstallUi();
  });

  if (navInstallApp) {
    navInstallApp.addEventListener("click", () => {
      closeDrawer();
      if (installFeedback) installFeedback.classList.add("hidden");
      syncPwaInstallUi();
      installModal.classList.remove("hidden");
    });
  }

  if (btnCloseInstall) {
    btnCloseInstall.addEventListener("click", () => installModal.classList.add("hidden"));
  }
  if (installModal) {
    installModal.addEventListener("click", (ev) => {
      if (ev.target === installModal) installModal.classList.add("hidden");
    });
  }

  if (btnTriggerPwaInstall) {
    btnTriggerPwaInstall.addEventListener("click", async () => {
      if (!deferredInstallPrompt) return;
      deferredInstallPrompt.prompt();
      const choice = await deferredInstallPrompt.userChoice.catch(() => null);
      if (choice && choice.outcome === "accepted") {
        deferredInstallPrompt = null;
        if (installFeedback) {
          installFeedback.textContent = "Instalando ALVoice Control en tu pantalla de inicio...";
          installFeedback.classList.remove("hidden");
        }
        syncPwaInstallUi();
      }
    });
  }

  syncPwaInstallUi();
  syncNotificationsUi();
  updateContextPill();
  connectWebSocket();
  refreshWorkstationStatus();
  syncConversationsSnapshot();
  setInterval(refreshWorkstationStatus, 15000);

  const initialConvParam = new URLSearchParams(window.location.search).get("conversation_id");
  if (initialConvParam) {
    openConversationItem(initialConvParam);
  } else if (!initialHasSshKey) {
    switchMainView("ssh");
  }
})();

const POLL_INTERVAL_MS = 8000;

const runsList = document.getElementById("runs-list");
const aiPrsList = document.getElementById("ai-prs-list");
const commentsList = document.getElementById("comments-list");
const repoLabel = document.getElementById("repo-label");
const connStatus = document.getElementById("conn-status");
const lastUpdated = document.getElementById("last-updated");
const chatLog = document.getElementById("chat-log");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const refreshBtn = document.getElementById("refresh-btn");
const clearChatBtn = document.getElementById("clear-chat-btn");

const statBuild = document.getElementById("stat-build");
const statTest = document.getElementById("stat-test");
const statRelease = document.getElementById("stat-release");
const statDeploy = document.getElementById("stat-deploy");
const statAiPrs = document.getElementById("stat-ai-prs");

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

function timeAgo(iso) {
  if (!iso) return "";
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

function statusBadge(run) {
  const key = run.conclusion || run.status || "unknown";
  return `<span class="status-badge status-${key}">${key.replace("_", " ")}</span>`;
}

function setStat(el, status) {
  // status: "success" | "failure" | "in_progress" | "queued" | undefined
  el.classList.remove("ok", "fail", "pending");
  if (status === "success") {
    el.textContent = "✅ Passed";
    el.classList.add("ok");
  } else if (status === "failure") {
    el.textContent = "❌ Failed";
    el.classList.add("fail");
  } else if (status === "in_progress" || status === "queued") {
    el.textContent = "⏳ Running";
    el.classList.add("pending");
  } else {
    el.textContent = "—";
  }
}

function updateStatStrip(phaseStatus, aiPrsCount) {
  // phaseStatus comes from the backend's real per-job lookup on the latest
  // run (see app.py's _map_jobs_to_phases) — actual phase state, not a
  // guess from the overall run conclusion.
  const phases = phaseStatus || {};
  const get = (key) => {
    const job = phases[key];
    if (!job) return undefined;
    return job.conclusion || job.status;
  };
  setStat(statBuild, get("build_and_scan"));
  setStat(statTest, get("test"));
  setStat(statRelease, get("release"));
  setStat(statDeploy, get("deploy"));
  statAiPrs.textContent = String(aiPrsCount ?? 0);
  statAiPrs.classList.toggle("accent", (aiPrsCount ?? 0) > 0);
}

function renderRuns(runs) {
  if (!runs || runs.length === 0) {
    runsList.innerHTML = `<div class="empty-state">No pipeline runs yet. Push to main or dispatch a run to see it here.</div>`;
    return;
  }
  runsList.innerHTML = runs
    .map(
      (r) => `
      <div class="run-card">
        <div class="run-card-top">
          <span class="run-title">${escapeHtml(r.name)}</span>
          ${statusBadge(r)}
        </div>
        <div class="run-meta">${escapeHtml(r.branch)} · ${r.event} · ${timeAgo(r.updated_at)}</div>
        <a class="run-link" href="${r.html_url}" target="_blank" rel="noopener">View on GitHub →</a>
      </div>`
    )
    .join("");
}

function renderAiPrs(prs) {
  if (!prs || prs.length === 0) {
    aiPrsList.innerHTML = `<div class="empty-state">No AI pull requests waiting for review right now.</div>`;
    return;
  }
  aiPrsList.innerHTML = prs
    .map(
      (p) => `
      <div class="pr-card">
        <div class="pr-card-top">
          <span class="pr-title">#${p.number} ${escapeHtml(p.title)}</span>
        </div>
        <div class="pr-meta">${escapeHtml(p.branch)} · opened ${timeAgo(p.created_at)}</div>
        <a class="pr-link" href="${p.html_url}" target="_blank" rel="noopener">Review PR →</a>
      </div>`
    )
    .join("");
}

function renderComments(comments) {
  if (!comments || comments.length === 0) {
    commentsList.innerHTML = `<div class="empty-state">No recent AI activity yet.</div>`;
    return;
  }
  commentsList.innerHTML = comments
    .map(
      (c) => `
      <div class="comment-card">
        <div class="comment-preview">${escapeHtml(c.preview)}</div>
        <div class="comment-meta">${escapeHtml(c.user)} · ${timeAgo(c.created_at)} ·
          <a class="comment-link" href="${c.html_url}" target="_blank" rel="noopener">Open →</a>
        </div>
      </div>`
    )
    .join("");
}

function renderFetchError(container, label) {
  container.innerHTML = `<div class="error-state">Couldn't load ${label} — check the backend logs or your GitHub token.</div>`;
}

async function fetchStatus() {
  try {
    const resp = await fetch("/api/status");
    if (!resp.ok) {
      const errBody = await resp.json().catch(() => ({}));
      throw new Error(errBody.detail || `HTTP ${resp.status}`);
    }
    const data = await resp.json();
    repoLabel.textContent = data.repo || "Unknown repo";
    connStatus.textContent = "● live";
    connStatus.className = "pill pill-ok";
    lastUpdated.textContent = `updated ${new Date().toLocaleTimeString()}`;

    renderRuns(data.recent_runs);
    renderAiPrs(data.ai_pull_requests);
    renderComments(data.recent_comments);
    updateStatStrip(data.latest_run_phase_status, (data.ai_pull_requests || []).length);
  } catch (err) {
    connStatus.textContent = "● connection error";
    connStatus.className = "pill pill-error";
    repoLabel.textContent = err.message || "Could not reach the dashboard backend / GitHub API";
    renderFetchError(runsList, "runs");
    renderFetchError(aiPrsList, "AI pull requests");
    renderFetchError(commentsList, "AI activity");
    console.error("Status fetch failed:", err);
  }
}

function addChatMessage(text, who, { pending = false, isError = false } = {}) {
  const div = document.createElement("div");
  div.className = `chat-msg chat-${who}${pending ? " pending" : ""}${isError ? " chat-error" : ""}`;
  div.textContent = text;
  chatLog.appendChild(div);
  chatLog.scrollTop = chatLog.scrollHeight;
  return div;
}

function setChatSending(sending) {
  chatInput.disabled = sending;
  chatForm.querySelector("button").disabled = sending;
}

async function sendChatMessage(message) {
  addChatMessage(message, "user");
  const pendingEl = addChatMessage("Thinking…", "bot", { pending: true });
  setChatSending(true);

  try {
    const resp = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    });
    const data = await resp.json();
    pendingEl.remove();
    if (!resp.ok) {
      addChatMessage(`Error: ${data.detail || "request failed"}`, "bot", { isError: true });
      return;
    }
    addChatMessage(data.reply, "bot");
    if (data.intent === "action" && data.dispatched) {
      setTimeout(fetchStatus, 3000);
    }
  } catch (err) {
    pendingEl.remove();
    addChatMessage(`Couldn't reach the backend: ${err.message}`, "bot", { isError: true });
  } finally {
    setChatSending(false);
    chatInput.focus();
  }
}

chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const message = chatInput.value.trim();
  if (!message) return;
  chatInput.value = "";
  sendChatMessage(message);
});

clearChatBtn.addEventListener("click", () => {
  chatLog.innerHTML = `
    <div class="chat-msg chat-bot">👋 Chat cleared. Ask me anything about the pipeline, or tell me to do something.</div>`;
});

document.querySelectorAll(".qa-btn").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const task = btn.dataset.task;
    let instruction = "";
    let target = "apps/sample-go-app";
    if (btn.dataset.prompt) {
      instruction = window.prompt("What should the AI do?", "add structured logging to main.go");
      if (!instruction) return;
    }
    addChatMessage(
      task === "custom" ? `Custom task: ${instruction}` : `Run "${task}"`,
      "user"
    );
    const pendingEl = addChatMessage("Dispatching to GitHub Actions…", "bot", { pending: true });
    try {
      const resp = await fetch("/api/dispatch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task, target, instruction }),
      });
      const data = await resp.json();
      pendingEl.remove();
      if (!resp.ok) {
        addChatMessage(`Error: ${data.detail || "dispatch failed"}`, "bot", { isError: true });
        return;
      }
      addChatMessage(
        `Dispatched "${task}". It'll appear in Recent Runs shortly, and if it makes a change it'll open a PR for you to review.`,
        "bot"
      );
      setTimeout(fetchStatus, 3000);
    } catch (err) {
      pendingEl.remove();
      addChatMessage(`Couldn't reach the backend: ${err.message}`, "bot", { isError: true });
    }
  });
});

refreshBtn.addEventListener("click", fetchStatus);

fetchStatus();
setInterval(fetchStatus, POLL_INTERVAL_MS);

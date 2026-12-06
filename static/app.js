const STATUS = {
  pending: "En attente", deploying: "Déploiement…", running: "En ligne",
  failed: "Échec", deleting: "Suppression…",
};
const FW = { django: "Django", flask: "Flask", nodejs: "Node.js", laravel: "Laravel", static: "Statique" };
let openLogId = null;

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function refresh() {
  try {
    const res = await fetch("/api/deployments");
    const apps = await res.json();
    $("#count").textContent = apps.length ? `(${apps.length})` : "";
    $("#apps").innerHTML = apps.length ? apps.map(card).join("") : '<div class="empty">Aucune application déployée.</div>';
  } catch (_) { /* serveur indisponible : on réessaie au prochain tick */ }
  if (openLogId) loadLogs(openLogId);
}

function card(a) {
  const busy = ["pending", "deploying", "deleting"].includes(a.status);
  return `<div class="app">
    <div class="app-head">
      <span class="app-name">${esc(a.name)}</span>
      <span class="status s-${a.status} ${busy ? "spin" : ""}">${STATUS[a.status] || a.status}</span>
    </div>
    <div class="meta">
      <span>${a.machine_type === "vm" ? "VM" : "LXC"} #${a.vmid}</span>
      <span>${FW[a.framework]}</span>
      <span>${esc(a.size)}</span>
      <span>${esc(a.ip)}</span>
      ${a.duration ? `<span>${a.duration}s</span>` : ""}
    </div>
    <div class="meta"><span>${esc(a.repo_url)} @ ${esc(a.branch)}</span></div>
    ${a.url ? `<div><a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.url)}</a></div>` : ""}
    ${a.error ? `<div class="errors">${esc(a.error)}</div>` : ""}
    <div class="actions">
      <button class="ghost" onclick="showLogs('${a.id}','${esc(a.name)}')">Journal</button>
      <button class="danger" ${busy ? "disabled" : ""} onclick="removeApp('${a.id}','${esc(a.name)}')">Supprimer</button>
    </div>
  </div>`;
}

async function loadLogs(id) {
  const res = await fetch(`/api/deployments/${id}/logs`);
  const { lines } = await res.json();
  const pre = $("#log-body");
  const atBottom = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 20;
  pre.textContent = lines.length ? lines.join("\n") : "(journal vide)";
  if (atBottom) pre.scrollTop = pre.scrollHeight;
}

window.showLogs = (id, name) => {
  openLogId = id;
  $("#log-title").textContent = `Journal Terraform — ${name}`;
  $("#log-dialog").showModal();
  loadLogs(id);
};
$("#log-close").onclick = () => { openLogId = null; $("#log-dialog").close(); };
$("#log-dialog").addEventListener("close", () => { openLogId = null; });

window.removeApp = async (id, name) => {
  if (!confirm(`Détruire « ${name} » ? La machine sera supprimée de Proxmox.`)) return;
  const res = await fetch(`/api/deployments/${id}`, { method: "DELETE" });
  if (!res.ok) alert((await res.json()).error || "Erreur");
  refresh();
};

$("#deploy-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = $("#submit-btn");
  btn.disabled = true; $("#form-errors").innerHTML = "";
  const data = Object.fromEntries(new FormData(e.target));
  try {
    const res = await fetch("/api/deploy", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
    });
    const body = await res.json();
    if (!res.ok) {
      $("#form-errors").innerHTML = (body.errors || ["Erreur"]).map(esc).join("<br>");
    } else {
      e.target.reset();
    }
  } finally {
    btn.disabled = false;
    refresh();
  }
});

refresh();
setInterval(refresh, 3000);

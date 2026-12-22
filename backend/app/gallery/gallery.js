"use strict";
const el = id => document.getElementById(id);
const tokenKey = "pixelforge.access_token";
const selected = new Set();
const pageSize = 12;
let offset = 0;
let page = new AbortController();
let urls = [];

function publishSelection() {
  el("count").textContent = selected.size + " selected for ZIP";
  window.dispatchEvent(new CustomEvent("pixelforge:selection", {detail: {jobIds: [...selected]}}));
}
window.PixelForgeGallery = {getSelectedJobIds: () => [...selected]};

function clearPage() {
  page.abort();
  page = new AbortController();
  el("detail").close();
  el("full").removeAttribute("src");
  el("cards").replaceChildren();
  urls.forEach(url => URL.revokeObjectURL(url));
  urls = [];
  el("previous").hidden = true;
  el("next").hidden = true;
}

function signOut(message = "") {
  sessionStorage.removeItem(tokenKey);
  clearPage();
  offset = 0;
  selected.clear();
  publishSelection();
  el("history").hidden = el("signout").hidden = true;
  el("signin").hidden = false;
  el("signin").reset();
  el("notice").textContent = message;
}

async function get(url, signal) {
  const response = await fetch(url, {signal, cache: "no-store",
    headers: {Authorization: "Bearer " + sessionStorage.getItem(tokenKey)}});
  if (response.status === 401 && !signal.aborted) signOut("Your session expired. Sign in again.");
  if (!response.ok) throw new Error("Request failed");
  return response;
}

function node(tag, text) {
  const item = document.createElement(tag);
  if (text !== undefined) item.textContent = text;
  return item;
}

function renderJob(job, signal) {
  const card = node("li");
  const preview = node("div");
  preview.className = "preview";
  const label = job.filter + " · Job " + job.id;
  const date = new Date(job.created_at).toLocaleString();
  card.append(preview, node("h2", label), node("p", job.status + " · " + date));
  el("cards").append(card);
  if (job.status !== "completed") {
    preview.textContent = "No completed result";
    return;
  }
  const open = node("button", "Open result");
  open.disabled = true;
  const choice = node("label");
  const box = node("input");
  box.type = "checkbox";
  box.checked = selected.has(job.id);
  box.addEventListener("change", () => {
    if (box.checked) selected.add(job.id);
    else selected.delete(job.id);
    publishSelection();
  });
  choice.append(box, " Select for ZIP");
  card.append(open, choice);
  preview.textContent = "Loading thumbnail…";
  loadPreview();

  async function loadPreview() {
    try {
      const response = await get("/jobs/" + encodeURIComponent(job.id) + "/result", signal);
      const blob = await response.blob();
      if (signal.aborted) return;
      const url = URL.createObjectURL(blob);
      urls.push(url);
      const thumb = node("img");
      thumb.alt = job.filter + " result";
      thumb.src = url;
      await thumb.decode();
      if (signal.aborted) return;
      preview.replaceChildren(thumb);
      open.disabled = false;
      open.onclick = () => {
        el("title").textContent = label;
        el("description").textContent = job.status + " · " + date;
        el("full").src = url;
        el("detail").showModal();
      };
    } catch {
      if (!signal.aborted) preview.textContent = "Preview unavailable";
    }
  }
}

async function loadHistory() {
  clearPage();
  const signal = page.signal;
  el("signin").hidden = true;
  el("history").hidden = el("signout").hidden = false;
  publishSelection();
  el("notice").textContent = "Loading history…";
  try {
    const response = await get("/jobs?limit=" + (pageSize + 1) + "&offset=" + offset, signal);
    const jobs = await response.json();
    if (signal.aborted) return;
    if (!jobs.length && offset) { offset = 0; return loadHistory(); }
    jobs.slice(0, pageSize).forEach(job => renderJob(job, signal));
    el("previous").hidden = !offset;
    el("next").hidden = jobs.length <= pageSize;
    el("notice").textContent = jobs.length ? "" : "No saved results yet. Your processed jobs will appear here.";
  } catch {
    if (!signal.aborted) el("notice").textContent = "Couldn’t load history. Use Refresh history to try again.";
  }
}

el("signin").onsubmit = async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button");
  button.disabled = true;
  el("notice").textContent = "Signing in…";
  try {
    const response = await fetch("/auth/login", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(Object.fromEntries(new FormData(form)))});
    if (!response.ok) throw new Error();
    sessionStorage.setItem(tokenKey, (await response.json()).access_token);
    form.reset();
    await loadHistory();
  } catch {
    el("notice").textContent = "Couldn’t sign in. Check your details and try again.";
  } finally { button.disabled = false; }
};
el("close").onclick = () => el("detail").close();
el("signout").onclick = () => signOut();
el("refresh").onclick = loadHistory;
el("previous").onclick = () => { offset -= pageSize; loadHistory(); };
el("next").onclick = () => { offset += pageSize; loadHistory(); };
window.addEventListener("pixelforge:signout", () => signOut());
if (sessionStorage.getItem(tokenKey)) loadHistory();
else signOut();

"use strict";
const $ = id => document.getElementById(id);
const jobs = new Map();
let selected = null;
let selectionVersion = 0;
let refreshing = false;
const metrics = ["ready", "running", "succeeded", "delayed", "dead"];
async function request(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    let detail;
    try { detail = (await response.json()).detail; } catch {}
    throw new Error(typeof detail === "string" ? detail : "Request failed (" + response.status + ")");
  }
  return response.json();
}
// Render server-controlled values as text, never as raw HTML.
function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
function pill(status) {
  const safe = ["queued","running","succeeded","retrying","dead"].includes(status) ? status : "unknown";
  return node("span", safe, "pill " + safe);
}
function renderHistory() {
  const body = $("history");
  body.replaceChildren();
  if (!jobs.size) {
    const row = node("tr"), cell = node("td","No jobs tracked yet.","muted");
    cell.colSpan = 5; row.append(cell); body.append(row); return;
  }
  for (const job of [...jobs.values()].reverse()) {
    const row = node("tr"), idCell = node("td"), button = node("button",job.id.slice(0,12) + "…");
    button.title = job.id; button.type = "button";
    button.addEventListener("click", () => track(job.id));
    idCell.append(button); row.append(idCell);
    for (const value of [job.task, job.priority, job.attempts + "/" + job.max_attempts]) row.append(node("td",value));
    const status = node("td"); status.append(pill(job.status)); row.append(status); body.append(row);
  }
}
function renderJob(job) {
  const area = $("inspector"); area.className = "details"; area.replaceChildren();
  const header = node("div",undefined,"details-head");
  header.append(node("strong",job.task + " task"),pill(job.status)); area.append(header,node("code",job.id));
  const grid = node("div",undefined,"detail-grid");
  for (const [label,value] of [["Priority",job.priority],["Attempts",job.attempts + " / " + job.max_attempts],["Submitted",new Date(job.created_at*1000).toLocaleTimeString()],["Task",job.task]]) {
    const cell = node("div"); cell.append(node("small",label),node("strong",value)); grid.append(cell);
  }
  area.append(grid,node("h3","Payload"),node("pre",JSON.stringify(job.payload,null,2)));
  if ("result" in job) area.append(node("h3","Result"),node("pre",JSON.stringify(job.result,null,2)));
  if (job.error) area.append(node("h3","Last error"),node("pre",job.error));
}
function remember(job) {
  jobs.set(job.id,job);
  if (jobs.size > 30) jobs.delete(jobs.keys().next().value);
  renderHistory();
}
function showError(error) {
  const area = $("inspector"); area.className = "empty";
  area.replaceChildren(node("h3","Unable to load job"),node("p",error.message));
}
async function track(id) {
  selected = id; $("job-id").value = id;
  const version = ++selectionVersion;
  try {
    const job = await request("/jobs/" + encodeURIComponent(id));
    if (version !== selectionVersion) return;
    remember(job); renderJob(job);
  } catch (error) {
    if (version === selectionVersion) showError(error);
  }
}
$("task").addEventListener("change", () => {
  $("payload").value = JSON.stringify($("task").value === "sum" ? {numbers:[2,3,5]} : $("task").value === "echo" ? {message:"Hello, queue!"} : {},null,2);
});
$("submit-form").addEventListener("submit", async event => {
  event.preventDefault();
  const message = $("submit-message"); message.className = "message";
  $("submit-btn").disabled = true;
  try {
    const payload = JSON.parse($("payload").value);
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) throw new Error("Payload must be a JSON object.");
    const job = await request("/jobs", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({task:$("task").value,payload,priority:Number($("priority").value),max_attempts:Number($("attempts").value)})});
    message.textContent = "Job submitted successfully."; remember(job); await track(job.id);
  } catch (error) { message.className = "message error"; message.textContent = error.message; }
  finally { $("submit-btn").disabled = false; }
});
$("lookup-form").addEventListener("submit",event => {event.preventDefault();track($("job-id").value.trim());});
// Prevent overlapping polling cycles and stale inspector updates when switching jobs.
async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    const data = await request("/metrics");
    for (const key of metrics) $(key).textContent = data[key];
    $("health").textContent = "Queue online"; $("health").className = "connection online";
    $("updated").textContent = "Updated " + new Date().toLocaleTimeString();
    const version = selectionVersion;
    const ids = [...new Set([...jobs.values()].filter(j=>!["succeeded","dead"].includes(j.status)).map(j=>j.id).concat(selected ? [selected] : []))];
    await Promise.allSettled(ids.map(async id => {
      const job = await request("/jobs/" + encodeURIComponent(id));
      remember(job);
      if (version === selectionVersion && selected === id) renderJob(job);
    }));
  } catch { $("health").textContent = "Queue offline"; $("health").className = "connection offline"; $("updated").textContent = "Metrics unavailable"; }
  finally { refreshing = false; }
}
refresh();
setInterval(refresh,2000);

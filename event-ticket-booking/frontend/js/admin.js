let target = CONFIG.NODES[0].id, nodes = [];
const titles = { dashboard: "Admin Dashboard", events: "Manage Events", bookings: "View Bookings", nodes: "Node Monitor", logs: "Distributed Logs", faults: "Fault Testing" };
const view = () => (titles[location.hash.slice(1)] ? location.hash.slice(1) : "dashboard");

function showView() {
  document.querySelectorAll("[data-view]").forEach((el) => (el.hidden = !el.dataset.view.split(" ").includes(view())));
  document.querySelectorAll("#menu a").forEach((a) => a.classList.toggle("active", a.hash === `#${view()}`));
  $("#title").textContent = titles[view()];
  refresh();
}

function renderStats(s) {
  const card = (label, key, icon, colour) => `<div class="card stat"><span class="circle ${colour}"><svg class="ic"><use href="#i-${icon}"/></svg></span><div>${label}<strong>${Number(s[key]).toLocaleString("en-US")}</strong>${s.trend ? `<small class="${key === "cancelled" ? "down" : "up"}">↑ +${esc(s.trend[key])}%</small>` : ""}</div></div>`;
  $("#stats").innerHTML = card("Total Bookings", "total", "ticket", "") + card("Confirmed", "confirmed", "check", "green") + card("Cancelled", "cancelled", "cross", "red");
}

function renderNodes() {
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  $("#nodes").innerHTML = nodes.map((n) => `<button class="node ${n.online && n.role === "leader" ? "leader" : ""} ${n.node_id === target ? "target" : ""}" data-node="${Number(n.node_id)}"><svg class="ic"><use href="#i-${n.online && n.role === "leader" ? "crown" : "server"}"/></svg><div>Node ${Number(n.node_id)}</div>${n.online ? esc(cap(n.role)) : "—"}<div><i class="dot ${n.online ? "green" : "red"}"></i>${n.online ? "Online" : "Offline"}</div></button>`).join("");
  const up = nodes.filter((n) => n.online);
  const split = new Set(nodes.map((n) => n.group).filter(Boolean)).size > 1;
  const hasLeader = up.some((n) => n.role === "leader");
  const [text, cls] = !hasLeader ? ["No Leader", "bad"] : up.length < nodes.length || split ? ["Degraded", "wait"] : ["All Systems Healthy", ""];
  $("#health").textContent = text; $("#health").className = `badge ${cls}`;
  const val = (v) => esc(v ?? "—");
  $("#clock-rows").innerHTML = nodes.map((n) => `<tr><td>Node ${Number(n.node_id)}</td><td>${val(n.lamport)}</td></tr>`).join("");
  $("#detail-rows").innerHTML = nodes.map((n) => `<tr><td>Node ${Number(n.node_id)}</td><td>${val(n.role)}</td><td>${val(n.term)}</td><td>${val(n.commit_index)}</td><td>${val(n.clock_skew_ms)}</td><td>${val(n.group)}</td></tr>`).join("");
  $('[data-fault="stop"] span').textContent = `Stop Node ${target}`;
  $('[data-fault="restart"] span').textContent = `Restart Node ${target}`;
}

async function refresh() {
  try {
    nodes = await API.cluster(); renderNodes();
    const colours = ["blue", "green", "purple", "grey", "red"];
    const logs = (await API.logs()).slice(0, view() === "logs" ? 100 : 3);
    // Dashboard reads oldest-to-newest like a timeline
    $("#log-rows").innerHTML = logs.reverse().map((l) => `<tr><td>${esc(l.time)}</td><td><i class="dot ${colours[(l.node_id - 1) % 5]}"></i>Node ${Number(l.node_id)}</td><td>${esc(l.event)}</td><td>${esc(l.lamport)}</td></tr>`).join("");
    renderStats(await API.stats());
    if (view() === "events") $("#event-rows").innerHTML = (await API.events()).map((e) => `<tr><td>${esc(e.name)}</td><td>${esc(e.date.replace("T", " "))}</td><td>${esc(e.venue)}</td></tr>`).join("");
    if (view() === "bookings") $("#booking-rows").innerHTML = (await API.bookings()).slice(-50).reverse().map((b) => `<tr><td>${esc(b.booking_id)}</td><td>${esc(b.user_id)}</td><td>${esc(b.seat_id)}</td><td>${badge(b.status)}</td><td>${b.status === "CONFIRMED" ? `<button class="link" data-cancel="${esc(b.booking_id)}">Cancel</button>` : ""}</td></tr>`).join("");
  } catch (e) { say(e.message); }
}

async function run(action) {
  try { say(await action(), true); } catch (e) { say(e.message); }
  refresh();
}

document.addEventListener("click", (e) => {
  const node = e.target.closest("[data-node]"), fault = e.target.closest("[data-fault]"), cancel = e.target.closest("[data-cancel]");
  if (node) { target = Number(node.dataset.node); renderNodes(); }
  if (cancel) run(async () => { await API.cancel(cancel.dataset.cancel); return "Booking cancelled"; });
  if (fault) {
    const type = fault.dataset.fault;
    const opts = { skew: { skew_ms: Number($("#skew-ms").value) }, delay: { delay_ms: Number($("#delay-ms").value) }, drop: { drop_percent: Number($("#drop-pct").value) } }[type];
    run(async () => { await API.fault(type, target, opts); return `${type} sent to node ${target}`; });
  }
});

$("#conflict").addEventListener("click", () => run(async () => {
  const free = (await API.seats(CONFIG.EVENT_ID)).find((s) => s.status === "available");
  if (!free) throw new Error("No free seat left to test with.");
  const results = await Promise.allSettled(["client-a", "client-b"].map((u) => API.book({ request_id: newRequestId(), user_id: u, event_id: CONFIG.EVENT_ID, seat_id: free.id })));
  const won = results.filter((r) => r.status === "fulfilled").length;
  if (won !== 1) throw new Error(`Seat ${free.id}: ${won} requests succeeded (expected exactly 1).`);
  return `Seat ${free.id}: exactly one of two requests succeeded.`;
}));

$("#event-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  run(async () => { await API.addEvent(data); e.target.reset(); return "Event added"; });
});

addEventListener("hashchange", showView);
showView();
setInterval(refresh, CONFIG.POLL_MS);

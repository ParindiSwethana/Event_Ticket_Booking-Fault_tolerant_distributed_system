// The only file that knows the backend URLs. Matches docs/api-contract.md
const API = (() => {
  if (CONFIG.DEMO) {
    const m = (name) => (...a) => MOCK(name, ...a);
    return Object.fromEntries(["events", "addEvent", "seats", "bookings", "book", "cancel", "stats", "cluster", "logs", "fault"].map((n) => [n, m(n)]));
  }
  let leaderUrl = CONFIG.NODES[0].url;
  async function http(base, path, method = "GET", body) {
    const res = await fetch(base + path, { method, headers: body && { "Content-Type": "application/json" }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(CONFIG.TIMEOUT_MS) });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(data.message || `HTTP ${res.status}`), { status: res.status, data });
    return data;
  }
  // Try the last known leader first, follow "not_leader" hints, fail over to other nodes.
  // Writes carry a request_id, so a retry must never book twice.
  async function call(path, method, body) {
    const queue = [leaderUrl, ...CONFIG.NODES.map((n) => n.url)];
    let last;
    for (let i = 0; i < queue.length && i < 8; i++) {
      try { const data = await http(queue[i], path, method, body); leaderUrl = queue[i]; return data; }
      catch (e) {
        last = e;
        const hint = e.data?.leader_url;
        if (hint) queue.splice(i + 1, 0, hint);
        else if (e.status && e.status < 500) throw e; // real rejection, e.g. seat taken
      }
    }
    throw new Error(`Cluster unavailable: ${last.message}`);
  }
  const q = encodeURIComponent;
  return {
    events: () => call("/api/events"),
    addEvent: (e) => call("/api/events", "POST", e),
    seats: (id) => call(`/api/events/${q(id)}/seats`),
    bookings: (user) => call(`/api/bookings${user ? `?user_id=${q(user)}` : ""}`),
    book: (b) => call("/api/bookings", "POST", b),
    cancel: (id) => call(`/api/bookings/${q(id)}`, "DELETE"),
    stats: () => call("/api/stats"),
    // Ask every node directly so a dead or partitioned node is visible
    cluster: () => Promise.all(CONFIG.NODES.map((n) => http(n.url, "/api/cluster/state").then((s) => ({ online: true, ...s })).catch(() => ({ node_id: n.id, online: false, role: "unknown" })))),
    logs: async () => {
      const all = await Promise.allSettled(CONFIG.NODES.map((n) => http(n.url, "/api/cluster/logs?limit=50")));
      return all.flatMap((r) => (r.status === "fulfilled" ? r.value : [])).sort((a, b) => b.lamport - a.lamport || b.node_id - a.node_id);
    },
    fault: (type, id, opts) => http(CONFIG.NODES.find((n) => n.id === id).url, `/api/faults/${type}`, "POST", opts || {}),
  };
})();
$("#mode").textContent = CONFIG.DEMO ? "Demo mode: simulated data in this browser (set DEMO: false in js/config.js to use the real cluster)." : "Live mode: connected to the cluster nodes.";

// Simulated backend for DEMO mode. It only imitates the API shapes for UI work.
// It is NOT an implementation of consensus, clocks or replication.
const MOCK = (() => {
  const KEY = "etb-demo-v1";
  const fresh = () => ({
    events: [{ id: "music-night-2026", name: "Music Night 2026", date: "2026-04-25T20:00", venue: "Singapore Indoor Stadium", description: "An unforgettable night with the biggest stars!" }],
    bookings: [{ booking_id: "BK001", request_id: "seed", user_id: "user-1", event_id: "music-night-2026", seat_id: "A3", status: "CONFIRMED" }],
    nodes: [1, 2, 3].map((id) => ({ node_id: id, role: id === 1 ? "leader" : "follower", online: true, term: 1, lamport: [12, 14, 15][id - 1], commit_index: 3, clock_skew_ms: 0, group: "A" })),
    logs: [["14:32:12", 3, "Booking confirmed", 14], ["14:32:11", 2, "Replicated booking data", 13], ["14:32:10", 1, "Booking request received", 12]].map(([time, node_id, event, lamport]) => ({ time, node_id, event, lamport })),
  });
  let db;
  const load = () => { try { db = JSON.parse(localStorage.getItem(KEY)) || db || fresh(); } catch { db = db || fresh(); } };
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(db)); } catch {} };
  const log = (n, event) => { n.lamport += 1; db.logs.unshift({ time: new Date().toTimeString().slice(0, 8), node_id: n.node_id, event, lamport: n.lamport }); db.logs.length = Math.min(db.logs.length, 100); };
  const leader = () => db.nodes.find((n) => n.role === "leader" && n.online);
  const elect = () => {
    const up = db.nodes.filter((n) => n.online);
    const major = ["A", "B"].map((g) => up.filter((n) => n.group === g)).find((m) => m.length > db.nodes.length / 2);
    const cur = leader();
    if (major && cur && major.includes(cur)) return;
    db.nodes.forEach((n) => (n.role = "follower"));
    if (major) { major[0].role = "leader"; const term = Math.max(...db.nodes.map((n) => n.term)) + 1; major.forEach((n) => (n.term = term)); log(major[0], `Elected leader for term ${term}`); }
  };
  const routes = {
    events: () => db.events,
    addEvent: (e) => db.events.push({ ...e, id: `ev-${Date.now()}`, description: "" }),
    seats: (eventId) => ["A", "B", "C"].flatMap((row) => [1, 2, 3, 4, 5].map((n) => {
      const id = row + n;
      return { id, row, price: 120, status: db.bookings.some((b) => b.event_id === eventId && b.seat_id === id && b.status === "CONFIRMED") ? "booked" : "available" };
    })),
    bookings: (userId) => db.bookings.filter((b) => !userId || b.user_id === userId),
    book: (req) => {
      const done = db.bookings.find((b) => b.request_id === req.request_id);
      if (done) return done;
      const l = leader();
      if (!l) throw new Error("No leader with a majority. Booking rejected.");
      if (db.bookings.some((b) => b.event_id === req.event_id && b.seat_id === req.seat_id && b.status === "CONFIRMED")) throw new Error(`Seat ${req.seat_id} is already booked.`);
      const b = { ...req, booking_id: `BK${String(db.bookings.length + 1).padStart(3, "0")}`, status: "CONFIRMED" };
      db.bookings.push(b); log(l, `Booking ${b.booking_id} confirmed (${b.seat_id})`);
      db.nodes.filter((n) => n.online && n.group === l.group).forEach((n) => { n.commit_index = l.commit_index + (n === l ? 1 : 0); if (n !== l) log(n, "Replicated booking data"); });
      db.nodes.filter((n) => n.online && n.group === l.group && n !== l).forEach((n) => (n.commit_index = l.commit_index));
      return b;
    },
    cancel: (id) => { const l = leader(); if (!l) throw new Error("No leader. Cannot cancel."); db.bookings.find((b) => b.booking_id === id).status = "CANCELLED"; log(l, `Booking ${id} cancelled`); },
    stats: () => { const extra = db.bookings.length - 1, cancelled = db.bookings.filter((b) => b.status === "CANCELLED").length; return { total: 1248 + extra, confirmed: 1230 + extra - cancelled, cancelled: 18 + cancelled, trend: { total: 12, confirmed: 12, cancelled: 1 } }; },
    cluster: () => db.nodes,
    logs: () => db.logs,
    fault: (type, id, opts) => {
      const n = db.nodes.find((x) => x.node_id === id);
      if (type === "stop") { n.online = false; n.role = "follower"; log(n, "Node stopped"); }
      if (type === "restart") { n.online = true; n.commit_index = Math.max(...db.nodes.map((x) => x.commit_index)); log(n, "Node restarted and caught up"); }
      if (type === "skew") { n.clock_skew_ms = opts.skew_ms; log(n, `Clock skewed by ${opts.skew_ms} ms`); }
      if (type === "partition") { db.nodes.forEach((x) => (x.group = x === n ? "B" : "A")); log(n, "Isolated by network partition"); }
      if (type === "heal") { db.nodes.forEach((x) => { x.group = "A"; x.clock_skew_ms = 0; if (x.online) x.commit_index = Math.max(...db.nodes.map((y) => y.commit_index)); }); log(n, "Network healed, faults reset"); }
      if (type === "delay" || type === "drop") log(n, `Simulated message ${type} (log only in demo)`);
      elect();
    },
  };
  return async (name, ...args) => { load(); const out = routes[name](...args); save(); return structuredClone(out ?? {}); };
})();

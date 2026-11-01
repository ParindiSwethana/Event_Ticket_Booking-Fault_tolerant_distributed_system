let seats = [], selected = null, showAll = false, eventName = "", busy = false, pending = null;

async function refresh() {
  try {
    const [events, s, bookings] = await Promise.all([API.events(), API.seats(CONFIG.EVENT_ID), API.bookings(CONFIG.USER_ID)]);
    const ev = events.find((e) => e.id === CONFIG.EVENT_ID);
    if (ev) {
      const d = new Date(ev.date);
      const day = d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
      eventName = ev.name;
      $("#ev-name").textContent = ev.name;
      $("#ev-sub").textContent = `Live Concert • ${day} • ${ev.venue}`;
      $("#ev-date").textContent = `${day}, ${d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}`;
      $("#ev-venue").textContent = ev.venue;
      $("#ev-desc").textContent = ev.description;
    }
    seats = s;
    if (!busy && seats.find((x) => x.id === selected)?.status === "booked") selected = null;
    renderSeats();
    const list = [...bookings].reverse().slice(0, showAll ? undefined : 3);
    $("#booking-rows").innerHTML = list.map((b) => `<tr><td><b>${esc(b.booking_id)}</b></td><td>${esc(events.find((e) => e.id === b.event_id)?.name || eventName)}</td><td>${esc(b.seat_id)}</td><td>${badge(b.status)}</td></tr>`).join("") || `<tr><td colspan="4">No bookings yet.</td></tr>`;
  } catch (e) { say(e.message); }
}

function renderSeats() {
  const rows = [...new Set(seats.map((s) => s.row))];
  $("#seat-map").innerHTML = rows.map((r) => `<div class="seat-row"><span>${esc(r)}</span>${seats.filter((s) => s.row === r).map((s) => `<button class="seat ${s.status === "booked" ? "booked" : s.id === selected ? "selected" : ""}" data-id="${esc(s.id)}" aria-pressed="${s.id === selected}" aria-label="Seat ${esc(s.id)} ${esc(s.status)}" ${s.status === "booked" ? "disabled" : ""}>${esc(s.id)}</button>`).join("")}</div>`).join("");
  const seat = seats.find((s) => s.id === selected);
  $("#sel-seat").textContent = seat?.id ?? "–";
  $("#sel-price").textContent = seat ? `$${seat.price}` : "–";
  $("#book").disabled = !seat || busy;
}

$("#seat-map").addEventListener("click", (e) => {
  const id = e.target.dataset.id;
  if (id) { selected = id; renderSeats(); }
});

$("#book").addEventListener("click", async () => {
  // Reuse the request_id when retrying the same seat after an unclear failure
  if (pending?.seat_id !== selected) pending = { request_id: newRequestId(), user_id: CONFIG.USER_ID, event_id: CONFIG.EVENT_ID, seat_id: selected };
  busy = true; renderSeats(); say("Booking…", true);
  try {
    const b = await API.book(pending);
    say(`Booking ${b.booking_id}: ${b.status.toLowerCase()}`, true);
    pending = null; selected = null;
  } catch (e) { say(e.message); }
  busy = false; refresh();
});

$("#view-all").addEventListener("click", (e) => { showAll = !showAll; e.target.textContent = showAll ? "Show Less" : "View All →"; refresh(); });
refresh();
setInterval(refresh, CONFIG.POLL_MS);

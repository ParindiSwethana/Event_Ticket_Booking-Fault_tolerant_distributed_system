// DEMO: true  -> runs fully in the browser with a simulated cluster (no backend needed)
// DEMO: false -> talks to the Python nodes below
const CONFIG = {
  DEMO: true,
  NODES: [
    { id: 1, url: "http://localhost:8001" },
    { id: 2, url: "http://localhost:8002" },
    { id: 3, url: "http://localhost:8003" },
  ],
  EVENT_ID: "music-night-2026",
  USER_ID: "user-1",
  POLL_MS: 2000,
  TIMEOUT_MS: 2500,
};

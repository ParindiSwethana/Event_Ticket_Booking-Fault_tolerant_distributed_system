# Event Ticket Booking: fault-tolerant distributed system

## Languages
| Part | Language / tool |
|---|---|
| Backend nodes | Python 3.12, FastAPI, REST |
| Frontend | HTML, CSS, JavaScript (no build step) |
| Storage | SQL (SQLite, one database per node) |
| Setup | Docker Compose (YAML) |
| Fault scripts | Bash |

## Folder structure (layered)
```
event-ticket-booking/
├── backend/app/
│   ├── main.py
│   ├── presentation/      HTTP routes and schemas
│   ├── application/       use cases (booking, events)
│   ├── domain/            models, rules, role interfaces
│   ├── distributed/       middleware layer
│   │   ├── time_ordering/     Member 1
│   │   ├── consensus/         Member 2
│   │   ├── fault_tolerance/   Member 3
│   │   └── replication/       Member 4
│   └── infrastructure/    storage, RPC, fault injector, logging
├── frontend/              index.html (customer), admin.html, css/, js/, img/
├── client/                concurrent CLI clients
├── scripts/               fault-injection scripts
├── tests/
├── docs/api-contract.md
└── docker-compose.yml
```
Calls go downwards: presentation -> application -> domain. The application layer uses the
distributed and infrastructure layers through the interfaces in `domain/ports.py`.

## Booking flow
1. Client sends a booking with a `request_id` to the leader.
2. Role 1 stamps it with a Lamport time.
3. Role 2 appends it to the leader log; Role 4 replicates it.
4. After a majority stores it, it is committed and the seat rule is applied in log order.
5. Role 3 detects failed nodes and brings restarted ones up to date.

## Run the dashboards now (demo data)
    cd frontend
    python -m http.server 8080
Open http://localhost:8080 (customer) and http://localhost:8080/admin.html (admin).

## Run with Docker
    docker compose up --build
The backend is a skeleton: nodes only answer `/api/cluster/state`. Keep `DEMO: true`
in `frontend/js/config.js` until the API in `docs/api-contract.md` is implemented.

## Notes
- Demo mode imitates the cluster for UI work only. It is not evidence for the report.
- 5 nodes are recommended for majority consensus: add node4 and node5 to Compose and `config.js`.
- There is no real login; Logout returns to the customer page.

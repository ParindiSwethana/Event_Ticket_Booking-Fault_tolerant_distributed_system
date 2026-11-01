"""Starter entry point: only reports node state. Add the routers as you build them."""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

NODE_ID = int(os.getenv("NODE_ID", "1"))

app = FastAPI(title=f"Ticket node {NODE_ID}")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8080"], allow_methods=["*"], allow_headers=["*"])


@app.get("/api/cluster/state")
def state():
    return {"node_id": NODE_ID, "role": "follower", "term": 0, "lamport": 0,
            "commit_index": 0, "clock_skew_ms": 0, "group": "A"}

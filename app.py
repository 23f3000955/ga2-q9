from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uuid
import time
import base64

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

TOTAL = 48
RATE_LIMIT = 15
WINDOW = 10

orders = [{"id": i} for i in range(1, TOTAL + 1)]

idempotency = {}
clients = {}


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    client = request.headers.get("X-Client-Id")

    if client:
        now = time.time()

        if client not in clients:
            clients[client] = []

        clients[client] = [
            t for t in clients[client]
            if now - t < WINDOW
        ]

        if len(clients[client]) >= RATE_LIMIT:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
                headers={"Retry-After": "10"},
            )

        clients[client].append(now)

    response = await call_next(request)
    return response


@app.post("/orders", status_code=201)
def create_order(idempotency_key: str = Header(..., alias="Idempotency-Key")):

    if idempotency_key in idempotency:
        return idempotency[idempotency_key]

    order = {
        "id": str(uuid.uuid4())
    }

    idempotency[idempotency_key] = order

    return order


@app.get("/orders")
def list_orders(limit: int = 10, cursor: str = None):

    start = 0

    if cursor:
        try:
            start = int(base64.b64decode(cursor).decode())
        except Exception:
            start = 0

    end = min(start + limit, TOTAL)

    items = orders[start:end]

    next_cursor = None

    if end < TOTAL:
        next_cursor = base64.b64encode(str(end).encode()).decode()

    return {
        "items": items,
        "next_cursor": next_cursor
    }
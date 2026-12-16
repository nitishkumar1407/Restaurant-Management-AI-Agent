import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

import main
from menu import CATEGORIES, PRICES, STOCK

app = FastAPI(title="Restaurant AI Agent")
lock = threading.Lock()  # one order step at a time, so stock stays correct


class Order(BaseModel):
    text: str
    thread_id: str | None = None
    action: str | None = None  # accept | new | cancel


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/menu")
def menu():
    return {c: [{"name": n, "price": PRICES[n], "stock": STOCK[n]} for n in names] for c, names in CATEGORIES.items()}


@app.post("/api/order")
def order(o: Order):
    with lock:
        try:
            if o.action:
                if not o.thread_id or not main.is_waiting(o.thread_id):
                    raise HTTPException(409, "That order has expired. Please order again.")
                thread_id = o.thread_id
                result = main.resume_order(thread_id, o.action, o.text)
            else:
                thread_id = str(uuid.uuid4())
                result = main.start_order(o.text, thread_id)
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(502, f"The agent could not process this: {error}")
    name = result.get("dish_name", "")
    total = PRICES.get(name, 0) * result.get("required_quantity", 0) if result.get("final_result") == "completed" else 0
    keys = ("messages", "waiting", "status", "final_result")
    return {"thread_id": thread_id, "total": total, **{k: result.get(k) for k in keys}}

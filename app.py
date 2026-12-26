import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field, StrictInt, StrictStr

from reservation_manager import BusinessError, ReservationManager


class ReservationRequest(BaseModel):
    id: StrictStr = Field(..., min_length=1, pattern=r"^[A-Za-z0-9_-]+$")
    sku: StrictStr = Field(..., min_length=1)
    quantity: StrictInt


def load_manager_from_config() -> ReservationManager:
    config_path = Path(os.getenv("APP_CONFIG", "examples/config.json"))
    with config_path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    return ReservationManager(data.get("stock", {}))


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.manager = load_manager_from_config()
    yield


app = FastAPI(title="Последняя коробка", lifespan=lifespan)


def get_manager() -> ReservationManager:
    if not hasattr(app.state, "manager"):
        app.state.manager = load_manager_from_config()
    return app.state.manager


@app.post("/reservations", status_code=201)
def create_reservation(payload: ReservationRequest) -> dict[str, str]:
    manager = get_manager()
    try:
        return manager.create_reservation(
            reservation_id=payload.id,
            sku=payload.sku,
            quantity=payload.quantity,
        )
    except BusinessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@app.delete("/reservations/{reservation_id}", status_code=204)
def cancel_reservation(reservation_id: str) -> Response:
    manager = get_manager()
    try:
        manager.cancel_reservation(reservation_id)
    except BusinessError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return Response(status_code=204)


@app.get("/state", status_code=200)
def get_state() -> dict[str, Any]:
    manager = get_manager()
    return manager.get_state()

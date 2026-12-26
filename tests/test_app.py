import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from reservation_manager import BusinessError, ReservationManager


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps({"stock": {"A": 5}}), encoding="utf-8")
    monkeypatch.setenv("APP_CONFIG", str(config_file))

    if hasattr(app.state, "manager"):
        delattr(app.state, "manager")

    with TestClient(app) as test_client:
        yield test_client


def test_reservation_manager_direct():
    manager = ReservationManager({"A": 3})
    assert manager.create_reservation("r1", "A", 2) == {"id": "r1"}
    assert manager.get_state() == {"available": {"A": 1}, "active_ids": ["r1"]}

    with pytest.raises(BusinessError) as exc_info:
        manager.create_reservation("r2", "A", 2)
    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "insufficient_stock"

    manager.cancel_reservation("r1")
    assert manager.get_state() == {"available": {"A": 3}, "active_ids": []}


def test_control_scenario(client: TestClient):
    # Шаг 1. Зарезервировать все 5 единиц под ID r1
    res1 = client.post("/reservations", json={"id": "r1", "sku": "A", "quantity": 5})
    assert res1.status_code == 201
    assert res1.json() == {"id": "r1"}

    # Шаг 2. Попробовать зарезервировать еще 1 единицу под ID r2
    res2 = client.post("/reservations", json={"id": "r2", "sku": "A", "quantity": 1})
    assert res2.status_code == 409
    assert res2.json() == {"detail": "insufficient_stock"}
    assert client.get("/state").json() == {"available": {"A": 0}, "active_ids": ["r1"]}

    # Шаг 3. Отменить резерв r1
    res_del = client.delete("/reservations/r1")
    assert res_del.status_code == 204
    assert res_del.content == b""

    # Шаг 4. Повторить запрос с ID r2
    res3 = client.post("/reservations", json={"id": "r2", "sku": "A", "quantity": 1})
    assert res3.status_code == 201
    assert res3.json() == {"id": "r2"}

    # Шаг 5. Проверить итоговое состояние
    assert client.get("/state").json() == {"available": {"A": 4}, "active_ids": ["r2"]}


def test_error_priority_and_id_lifecycle(client: TestClient):
    client.post("/reservations", json={"id": "r1", "sku": "A", "quantity": 1})

    # 1. duplicate_id приоритетнее unknown_sku и invalid_quantity
    res_dup = client.post(
        "/reservations",
        json={"id": "r1", "sku": "UNKNOWN", "quantity": 0},
    )
    assert res_dup.status_code == 409
    assert res_dup.json() == {"detail": "duplicate_id"}

    # 2. unknown_sku приоритетнее invalid_quantity
    res_sku = client.post(
        "/reservations",
        json={"id": "r2", "sku": "UNKNOWN", "quantity": 0},
    )
    assert res_sku.status_code == 404
    assert res_sku.json() == {"detail": "unknown_sku"}

    # 3. invalid_quantity (< 1)
    res_qty = client.post(
        "/reservations",
        json={"id": "r2", "sku": "A", "quantity": 0},
    )
    assert res_qty.status_code == 422
    assert res_qty.json() == {"detail": "invalid_quantity"}

    # ID отклонённого запроса (r2) остаётся свободным
    res_ok = client.post("/reservations", json={"id": "r2", "sku": "A", "quantity": 2})
    assert res_ok.status_code == 201

    # Отмена несуществующего резерва -> 404 not_active
    res_not_active = client.delete("/reservations/missing")
    assert res_not_active.status_code == 404
    assert res_not_active.json() == {"detail": "not_active"}

    # Отмена r1 -> повторная отмена r1 -> 404 not_active
    assert client.delete("/reservations/r1").status_code == 204
    assert client.delete("/reservations/r1").status_code == 404

    # Повторное использование отменённого ID r1 запрещено -> 409 duplicate_id
    res_reuse = client.post("/reservations", json={"id": "r1", "sku": "A", "quantity": 1})
    assert res_reuse.status_code == 409
    assert res_reuse.json() == {"detail": "duplicate_id"}


def test_sorting_and_validation(client: TestClient):
    client.post("/reservations", json={"id": "r10", "sku": "A", "quantity": 1})
    client.post("/reservations", json={"id": "r02", "sku": "A", "quantity": 1})
    assert client.get("/state").json()["active_ids"] == ["r02", "r10"]

    # Отсутствующее обязательное поле
    assert client.post("/reservations", json={"id": "r3", "sku": "A"}).status_code == 422

    # Некорректный формат ID (кириллица / пробел)
    assert (
        client.post("/reservations", json={"id": "резерв 1", "sku": "A", "quantity": 1}).status_code
        == 422
    )

    # Строгая проверка целых чисел (bool и float не допускаются)
    assert (
        client.post("/reservations", json={"id": "r4", "sku": "A", "quantity": True}).status_code
        == 422
    )
    assert (
        client.post("/reservations", json={"id": "r5", "sku": "A", "quantity": 1.5}).status_code
        == 422
    )

    # Синтаксически некорректный JSON
    res_bad = client.post(
        "/reservations",
        content="{invalid",
        headers={"Content-Type": "application/json"},
    )
    assert res_bad.status_code == 422

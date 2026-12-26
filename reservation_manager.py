import re
from typing import Any

ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class BusinessError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


class ReservationManager:
    def __init__(self, stock: dict[str, int]) -> None:
        self._available: dict[str, int] = dict(stock)
        self._active_reservations: dict[str, tuple[str, int]] = {}
        self._used_ids: set[str] = set()

    def create_reservation(self, reservation_id: str, sku: str, quantity: int) -> dict[str, str]:
        if not ID_PATTERN.match(reservation_id):
            raise BusinessError(422, "invalid_id")

        # 1. ID уже использовался в успешном резерве -> 409 duplicate_id
        if reservation_id in self._used_ids:
            raise BusinessError(409, "duplicate_id")

        # 2. Артикул отсутствует в начальных данных -> 404 unknown_sku
        if sku not in self._available:
            raise BusinessError(404, "unknown_sku")

        # 3. Количество меньше 1 -> 422 invalid_quantity
        if quantity < 1:
            raise BusinessError(422, "invalid_quantity")

        # 4. Доступного остатка не хватает -> 409 insufficient_stock
        if self._available[sku] < quantity:
            raise BusinessError(409, "insufficient_stock")

        self._available[sku] -= quantity
        self._active_reservations[reservation_id] = (sku, quantity)
        self._used_ids.add(reservation_id)

        return {"id": reservation_id}

    def cancel_reservation(self, reservation_id: str) -> None:
        if reservation_id not in self._active_reservations:
            raise BusinessError(404, "not_active")

        sku, quantity = self._active_reservations.pop(reservation_id)
        self._available[sku] += quantity

    def get_state(self) -> dict[str, Any]:
        return {
            "available": dict(self._available),
            "active_ids": sorted(self._active_reservations.keys()),
        }

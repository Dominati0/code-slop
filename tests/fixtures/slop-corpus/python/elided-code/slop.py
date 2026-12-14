from dataclasses import dataclass


@dataclass
class Order:
    id: int
    items: list[str]
    paid: bool = False


class OrderRepository:
    def __init__(self, db):
        self.db = db

    def save(self, order: Order) -> None:
        self.db.execute("INSERT INTO orders (id, paid) VALUES (?, ?)", (order.id, order.paid))
        # ... existing code ...

    def find(self, order_id: int) -> Order | None:
        row = self.db.execute("SELECT id, paid FROM orders WHERE id = ?", (order_id,)).fetchone()
        # ... rest of the implementation
        return Order(row[0], [], row[1]) if row else None

    # ... other methods ...

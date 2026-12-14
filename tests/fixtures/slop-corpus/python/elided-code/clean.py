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
        self.db.executemany("INSERT INTO order_items (order_id, name) VALUES (?, ?)",
                            [(order.id, name) for name in order.items])

    def find(self, order_id: int) -> Order | None:
        row = self.db.execute("SELECT id, paid FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            return None
        items = [name for (name,) in self.db.execute("SELECT name FROM order_items WHERE order_id = ?",
                                                     (order_id,))]
        return Order(row[0], items, row[1])

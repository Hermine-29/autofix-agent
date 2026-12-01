"""A tiny shop inventory."""


class Inventory:
    def __init__(self, stock=None):
        # Use a new dict for each instance to avoid shared mutable default
        self.stock = {} if stock is None else dict(stock)

    def add(self, name, qty):
        self.stock[name] = self.stock.get(name, 0) + qty

    def remove(self, name, qty):
        if self.stock.get(name, 0) < qty:
            raise ValueError(f"not enough {name}")
        self.stock[name] -= qty
        # Remove entry if quantity drops to zero
        if self.stock[name] == 0:
            del self.stock[name]

    def total_items(self):
        # Return total quantity of all items, not just distinct product count
        return sum(self.stock.values())


# --- CHECKS (do not edit below) ---
if __name__ == "__main__":
    a = Inventory()
    a.add("pen", 5)
    a.add("book", 2)
    b = Inventory()
    assert b.total_items() == 0, "a brand-new inventory must be empty"
    assert a.total_items() == 7, "total_items counts units, not distinct products"
    a.remove("pen", 5)
    assert a.total_items() == 2
    try:
        a.remove("book", 10)
    except ValueError:
        pass
    else:
        raise AssertionError("removing more than in stock must raise ValueError")
    print("All checks passed")

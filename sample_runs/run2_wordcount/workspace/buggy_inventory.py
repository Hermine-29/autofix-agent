"""A tiny shop inventory."""


class Inventory:
    def __init__(self, stock={}):
        self.stock = stock

    def add(self, name, qty):
        self.stock[name] = self.stock.get(name, 0) + qty

    def remove(self, name, qty):
        if self.stock.get(name, 0) < qty:
            raise ValueError(f"not enough {name}")
        self.stock[name] -= qty

    def total_items(self):
        return len(self.stock)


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

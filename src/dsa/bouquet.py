"""Bouquet builder: greedy algorithm that fits a budget and the current stock."""

from dataclasses import dataclass, field

from src.dsa.catalog import Catalog, Product

MIN_STEMS = 3


@dataclass
class Bouquet:
    items: list = field(default_factory=list)  # [(Product, quantity), ...]

    @property
    def total(self) -> float:
        return sum(product.price * qty for product, qty in self.items)

    def describe(self) -> str:
        parts = [f"{qty} {product.name}" for product, qty in self.items]
        return " + ".join(parts) + f" (${self.total:.0f})"


def build_bouquet(catalog: Catalog, budget: float, main_flower: str = None,
                  max_stems: int = 24):
    """Return the best Bouquet for `budget`, or None if it can't be done.

    Greedy strategy:
      1. Reserve money for one bunch of the cheapest foliage.
      2. Spend as much as possible on the main flower (the customer's choice,
         or the most expensive flower in stock), capped by stock and max_stems.
      3. Use leftover money on other flowers, most expensive first.
    """
    flowers = catalog.in_stock("flor")
    if not flowers:
        return None

    if main_flower:
        main = catalog.find(main_flower)
        if main is None or main.kind != "flor" or main.stock == 0:
            return None
    else:
        main = max(flowers, key=lambda p: p.price)

    bouquet = Bouquet()
    remaining = budget

    foliage = sorted(catalog.in_stock("follaje"), key=lambda p: p.price)
    if foliage and foliage[0].price < remaining:
        bouquet.items.append((foliage[0], 1))
        remaining -= foliage[0].price

    stems = min(main.stock, max_stems, int(remaining // main.price))
    if stems < MIN_STEMS:
        return None
    bouquet.items.insert(0, (main, stems))
    remaining -= stems * main.price

    others = sorted((p for p in flowers if p.id != main.id),
                    key=lambda p: p.price, reverse=True)
    for product in others:
        if product.price <= remaining:
            bouquet.items.insert(-1 if foliage else len(bouquet.items), (product, 1))
            remaining -= product.price

    return bouquet

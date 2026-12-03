"""Product catalog: a hash map (id -> Product) plus a trie (name -> id)."""

from dataclasses import dataclass

from src.dsa.trie import Trie, normalize


@dataclass
class Product:
    id: int
    name: str
    price: float  # MXN per stem (or per bunch for foliage)
    stock: int
    color: str
    kind: str     # "flor" or "follaje"


class Catalog:
    def __init__(self):
        self.products = {}   # hash map: id -> Product, O(1) lookup
        self.names = Trie()  # trie: name -> id, for typed text

    def add(self, product: Product) -> None:
        self.products[product.id] = product
        self.names.insert(product.name, product.id)

    def get(self, product_id: int):
        return self.products.get(product_id)

    def find(self, query: str):
        """Turn what a customer typed into a Product, or None.

        Tries, in order: exact name, prefix ('rosas' -> 'rosas rojas'),
        then a one-typo match ('rosaz rojas').
        """
        query = normalize(query)
        product_id = self.names.search(query)
        if product_id is None:
            matches = self.names.autocomplete(query, limit=1)
            if matches:
                product_id = matches[0][1]
        if product_id is None:
            matches = self.names.fuzzy_search(query, max_dist=1)
            if matches:
                product_id = matches[0][1]
        return self.products.get(product_id) if product_id is not None else None

    def in_stock(self, kind: str) -> list:
        return [p for p in self.products.values() if p.kind == kind and p.stock > 0]

    def reduce_stock(self, product_id: int, qty: int) -> bool:
        product = self.products.get(product_id)
        if product is None or qty > product.stock:
            return False
        product.stock -= qty
        return True


def sample_catalog() -> Catalog:
    """Demo data. Replace with a real florist's list and prices."""
    catalog = Catalog()
    rows = [
        (1, "rosas rojas", 25, 60, "rojo", "flor"),
        (2, "rosas rosas", 25, 40, "rosa", "flor"),
        (3, "girasol", 30, 20, "amarillo", "flor"),
        (4, "tulipan", 28, 30, "mixto", "flor"),
        (5, "gerbera", 18, 30, "mixto", "flor"),
        (6, "lirio", 35, 15, "blanco", "flor"),
        (7, "eucalipto", 15, 50, "verde", "follaje"),
    ]
    for row in rows:
        catalog.add(Product(*row))
    return catalog

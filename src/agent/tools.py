"""Tools the agent can call. Each one is a thin wrapper around the code in src/dsa.

The docstrings matter: Gemini reads them to decide when to call each tool.
Every tool returns a plain dict so the result can be sent back to the model.
"""

import os
import threading
from datetime import date

from src.dsa.bouquet import build_bouquet
from src.dsa.catalog import sample_catalog
from src.dsa.orders import Order, OrderQueue
from src.dsa.slots import DeliverySlots
from src.storage import Storage

# Shop state. The data structures live in memory; reset() (called at the bottom of
# this file) fills them from the SQLite database, so nothing is lost on restart.
catalog = slots = orders = _storage = None
owner_alerts = []
_quotes = {}        # quote_id -> Bouquet, so an order is exactly what was quoted
_next_quote_id = 1
_order_lock = threading.Lock()  # web, Telegram and Gemini threads share one shop

WEEKDAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre"]


def reset(db_path: str = None) -> None:
    """(Re)load the whole shop from the database. Use ':memory:' for a blank shop (tests)."""
    global catalog, slots, orders, owner_alerts, _storage, _next_quote_id
    if _storage is not None:
        _storage.close()
    _storage = Storage(db_path or os.getenv("FLOWER_DB", "data/flowershop.db"))

    catalog = sample_catalog()
    saved_stock = _storage.load_stock()
    for product in catalog.products.values():
        if product.id in saved_stock:
            product.stock = saved_stock[product.id]
        else:
            _storage.save_stock(product.id, product.stock)  # first run: seed the table

    slots = DeliverySlots(capacity=3)
    slots.booked = _storage.load_bookings()

    orders = OrderQueue()
    for row in _storage.load_orders():
        orders.restore(Order(*row))

    owner_alerts = _storage.load_alerts()
    _quotes.clear()
    _next_quote_id = 1


def date_text(iso: str) -> str:
    """'2026-12-05' -> 'sábado 5 de diciembre' (weekday computed, never guessed)."""
    d = date.fromisoformat(iso)
    return f"{WEEKDAYS[d.weekday()]} {d.day} de {MONTHS[d.month - 1]}"


def search_products(query: str) -> dict:
    """Busca un producto del catálogo por nombre (tolera errores de ortografía).
    Devuelve precio por tallo (MXN) y existencias."""
    product = catalog.find(query)
    if product is None:
        return {"found": False}
    return {"found": True, "name": product.name, "price_mxn": product.price,
            "stock": product.stock, "kind": product.kind}


def make_bouquet(budget: float, flower: str = "") -> dict:
    """Arma el mejor ramo posible para un presupuesto en pesos mexicanos.
    `flower` es la flor principal preferida (opcional, ej. 'rosas rojas').
    Devuelve un quote_id: create_order lo necesita para crear exactamente este ramo."""
    global _next_quote_id
    bouquet = build_bouquet(catalog, budget, flower or None)
    if bouquet is None:
        return {"possible": False,
                "reason": "No alcanza el presupuesto, no hay existencias o no existe esa flor."}
    quote_id = _next_quote_id
    _next_quote_id += 1
    _quotes[quote_id] = bouquet
    return {"possible": True, "quote_id": quote_id, "description": bouquet.describe(),
            "total_mxn": bouquet.total,
            "items": [{"name": p.name, "quantity": q} for p, q in bouquet.items]}


def check_delivery_slots(delivery_date: str, from_hour: int = 10) -> dict:
    """Ventanas de entrega con lugar para una fecha (formato YYYY-MM-DD),
    a partir de la hora indicada (0-23). Mañana=10, tarde=12, noche=18."""
    if not _valid_date(delivery_date):
        return {"error": "Fecha inválida, usa el formato YYYY-MM-DD."}
    windows = slots.available(delivery_date, from_hour)
    return {"date": delivery_date, "date_text": date_text(delivery_date),
            "windows": [{"start": s, "end": e} for s, e in windows]}


def create_order(customer: str, quote_id: int, delivery_date: str, start_hour: int) -> dict:
    """Crea el pedido con el ramo exacto de `quote_id` (el que devolvió make_bouquet),
    reserva la ventana que empieza a `start_hour`, descuenta existencias y lo mete a la
    cola de la dueña. Llamar solo después de que el cliente confirme."""
    with _order_lock:
        if not _valid_date(delivery_date):
            return {"created": False, "reason": "Fecha inválida, usa el formato YYYY-MM-DD."}
        bouquet = _quotes.get(quote_id)
        if bouquet is None:
            return {"created": False, "reason": "No encuentro esa cotización: arma el ramo otra vez."}
        if any(product.stock < qty for product, qty in bouquet.items):
            return {"created": False, "reason": "Ya no hay existencias suficientes para ese ramo."}
        if not slots.book(delivery_date, start_hour):
            return {"created": False, "reason": "Esa ventana de entrega ya no tiene lugar."}
        for product, qty in bouquet.items:
            catalog.reduce_stock(product.id, qty)
        del _quotes[quote_id]
        order = orders.add(customer, bouquet.describe(), bouquet.total, delivery_date, start_hour)
        _storage.record_order(
            order,
            {product.id: product.stock for product, _ in bouquet.items},
            (delivery_date, start_hour, slots.booked[(delivery_date, start_hour)]))
        return {"created": True, "order_id": order.id, "description": order.description,
                "total_mxn": order.total, "date_text": date_text(delivery_date),
                "window": f"{start_hour}:00 a {start_hour + 2}:00"}


def notify_owner(reason: str) -> dict:
    """Avisa a la dueña para que atienda ella al cliente (pidió una persona,
    pedido grande, queja, etc.)."""
    owner_alerts.append(reason)
    _storage.add_alert(reason)
    return {"notified": True}


def _valid_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


reset()

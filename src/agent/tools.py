"""Tools the agent can call. Each one is a thin wrapper around the code in src/dsa.

The docstrings matter: Gemini reads them to decide when to call each tool.
Every tool returns a plain dict so the result can be sent back to the model.
"""

from datetime import date

from src.dsa.bouquet import build_bouquet
from src.dsa.catalog import sample_catalog
from src.dsa.orders import OrderQueue
from src.dsa.slots import DeliverySlots

# Shop state for the demo (in memory; restarting the app resets it)
catalog = sample_catalog()
slots = DeliverySlots(capacity=3)
orders = OrderQueue()
owner_alerts = []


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
    `flower` es la flor preferida del cliente (opcional, ej. 'rosas rojas')."""
    bouquet = build_bouquet(catalog, budget, flower or None)
    if bouquet is None:
        return {"possible": False,
                "reason": "No alcanza el presupuesto, no hay existencias o no existe esa flor."}
    return {"possible": True, "description": bouquet.describe(), "total_mxn": bouquet.total,
            "items": [{"name": p.name, "quantity": q} for p, q in bouquet.items]}


def check_delivery_slots(delivery_date: str, from_hour: int = 10) -> dict:
    """Ventanas de entrega con lugar para una fecha (formato YYYY-MM-DD),
    a partir de la hora indicada (0-23). Mañana=10, tarde=12, noche=18."""
    if not _valid_date(delivery_date):
        return {"error": "Fecha inválida, usa el formato YYYY-MM-DD."}
    windows = slots.available(delivery_date, from_hour)
    return {"date": delivery_date, "windows": [{"start": s, "end": e} for s, e in windows]}


def create_order(customer: str, budget: float, delivery_date: str,
                 start_hour: int, flower: str = "") -> dict:
    """Crea el pedido: arma el ramo, reserva la ventana de entrega que empieza a
    `start_hour`, descuenta existencias y lo mete a la cola de la dueña.
    Llamar solo después de que el cliente confirme."""
    if not _valid_date(delivery_date):
        return {"created": False, "reason": "Fecha inválida, usa el formato YYYY-MM-DD."}
    bouquet = build_bouquet(catalog, budget, flower or None)
    if bouquet is None:
        return {"created": False, "reason": "No se pudo armar el ramo."}
    if not slots.book(delivery_date, start_hour):
        return {"created": False, "reason": "Esa ventana de entrega ya no tiene lugar."}
    for product, qty in bouquet.items:
        catalog.reduce_stock(product.id, qty)
    order = orders.add(customer, bouquet.describe(), bouquet.total, delivery_date, start_hour)
    return {"created": True, "order_id": order.id, "description": order.description,
            "total_mxn": order.total, "date": delivery_date, "start_hour": start_hour}


def notify_owner(reason: str) -> dict:
    """Avisa a la dueña para que atienda ella al cliente (pidió una persona,
    pedido grande, queja, etc.)."""
    owner_alerts.append(reason)
    return {"notified": True}


def _valid_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False

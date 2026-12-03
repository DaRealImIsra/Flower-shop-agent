"""Web app for the demo. Run from the repo root:  python -m src.channels.web_chat

Two tabs: the customer's chat, and the owner's dashboard (order queue, stock, alerts).
"""

import mimetypes

import gradio as gr

from src.agent import tools
from src.agent.loop import handle_message, handle_photo


def respond(message, history, request: gr.Request):
    user_id = request.session_hash if request else "web"
    if isinstance(message, str):  # plain text
        return handle_message(user_id, message)
    text, files = message.get("text", ""), message.get("files", [])
    if files:  # the customer attached a photo
        first = files[0]
        path = first if isinstance(first, str) else first.get("path")
        with open(path, "rb") as f:
            image = f.read()
        return handle_photo(user_id, image, mimetypes.guess_type(path)[0] or "image/jpeg", text)
    return handle_message(user_id, text)


def orders_table():
    # upcoming() reads the heap: earliest delivery first
    return [[o.id, o.date, f"{o.start_hour}:00", o.customer, o.description, o.total]
            for o in tools.orders.upcoming(50)]


def stock_table():
    return [[p.name, p.kind, p.price, p.stock] for p in tools.catalog.products.values()]


def alerts_table():
    return [[a] for a in tools.owner_alerts] or [["Sin avisos"]]


def refresh():
    return orders_table(), stock_table(), alerts_table()


with gr.Blocks(title="Florería Rosa") as demo:
    gr.Markdown("# Florería Rosa 🌷")

    with gr.Tab("Cliente (chat)"):
        gr.ChatInterface(
            respond,
            multimodal=True,
            description="Asistente virtual para pedidos (puedes subir una foto de un ramo). Prueba: «ramo de rosas rojas de $500 para mañana en la tarde».",
        )

    with gr.Tab("Dueña (panel)"):
        gr.Markdown("### Próximas entregas (ordenadas por fecha y hora)")
        orders = gr.Dataframe(
            headers=["#", "Fecha", "Hora", "Cliente", "Pedido", "Total MXN"],
            interactive=False)
        gr.Markdown("### Inventario")
        stock = gr.Dataframe(
            headers=["Producto", "Tipo", "Precio MXN", "Existencias"], interactive=False)
        gr.Markdown("### Avisos (clientes que piden una persona)")
        alerts = gr.Dataframe(headers=["Aviso"], interactive=False)

        outputs = [orders, stock, alerts]
        gr.Button("Actualizar").click(refresh, outputs=outputs)
        gr.Timer(3).tick(refresh, outputs=outputs)  # auto-refresh every 3 s
        demo.load(refresh, outputs=outputs)

if __name__ == "__main__":
    demo.launch()

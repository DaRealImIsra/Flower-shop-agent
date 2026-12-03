"""Web chat for the demo. Run from the repo root:  python -m src.channels.web_chat

Type /pedidos in the chat to see the owner's order queue.
"""

import gradio as gr

from src.agent.loop import handle_message


def respond(message, history, request: gr.Request):
    user_id = request.session_hash if request else "web"
    return handle_message(user_id, message)


demo = gr.ChatInterface(
    respond,
    title="Florería Rosa 🌷",
    description="Asistente virtual para pedidos. Prueba: «ramo de rosas rojas de $500 para mañana en la tarde».",
)

if __name__ == "__main__":
    demo.launch()

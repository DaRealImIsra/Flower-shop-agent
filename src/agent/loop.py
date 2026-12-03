"""The agent. `handle_message(user_id, text)` is the only function channels call.

With a Gemini key: the model reads the message, decides which tool to call, we run
it, the result goes back to the model, and this repeats (max 5 calls) until it can
answer. The google-genai SDK runs that loop for us ("automatic function calling").

Without a key (or if the API fails): a simple keyword-based fallback uses the same
tools, so the demo always works.
"""

import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import date, timedelta

from dotenv import load_dotenv

from src.agent import tools

try:
    from google import genai
    from google.genai import types
except ImportError:  # the fallback still works without the SDK
    genai = None

load_dotenv()

SHOP = "Florería Rosa"
MODELS = [m for m in (os.getenv("GEMINI_MODEL"), "gemini-2.5-flash", "gemini-3.5-flash") if m]
TOOLS = [tools.search_products, tools.make_bouquet, tools.check_delivery_slots,
         tools.create_order, tools.notify_owner]

GREETING = (f"¡Hola! Soy el asistente virtual de {SHOP} 🌷 Te ayudo a armar tu pedido. "
            "Si prefieres hablar con una persona, escribe 'humano'.")


def _system_prompt() -> str:
    today = date.today()
    return f"""Eres el asistente virtual de {SHOP}, una florería en México. Hoy es {today.isoformat()}.
- Habla en español de México, cálido y breve, con algún emoji.
- Al inicio presenta como el asistente virtual de la florería. Nunca digas que eres una persona; si te preguntan, responde con la verdad.
- Nunca inventes productos, precios ni existencias: usa siempre las herramientas.
- Para armar un ramo usa make_bouquet (solo una flor principal más acompañantes; si piden otra mezcla, explica que no se puede y ofrece alternativas con make_bouquet). Para horarios usa check_delivery_slots (convierte 'mañana', 'pasado mañana', etc. a fecha YYYY-MM-DD; hora de inicio: mañana=10, tarde=12, noche=18).
- create_order necesita el quote_id que devolvió make_bouquet. Solo ofrece ramos que make_bouquet devolvió. Antes de crear el pedido resume ramo, precio y horario, y pide confirmación.
- En la confirmación final copia EXACTO la descripción, el total, date_text y la ventana que devolvió create_order. Nunca cambies flores ni cantidades, y nunca escribas el día de la semana por tu cuenta: usa date_text. Solo hay entrega a domicilio. Pregunta el nombre del cliente si no lo sabes.
- Si piden hablar con una persona, es un pedido grande (bodas, eventos) o una queja, usa notify_owner y avísale al cliente.
- Si algo no se puede (presupuesto bajo, sin horarios), ofrece una alternativa."""


# --- Gemini --------------------------------------------------------------

_client = None
_chats = {}          # (user_id, model) -> chat with history
_bad_models = set()  # models that returned "not found"


def _ask_gemini_slow(user_id: str, text: str):
    """Reply from Gemini, or None if unavailable (no key, rate limit, error)."""
    global _client
    key = os.getenv("GEMINI_API_KEY")
    if genai is None or not key:
        return None
    if _client is None:
        _client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=20000))

    for model in MODELS:
        if model in _bad_models:
            continue
        try:
            if (user_id, model) not in _chats:
                config = types.GenerateContentConfig(
                    system_instruction=_system_prompt(),
                    tools=TOOLS,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(
                        maximum_remote_calls=5),
                )
                _chats[(user_id, model)] = _client.chats.create(model=model, config=config)
            return _chats[(user_id, model)].send_message(text).text or None
        except Exception as error:  # noqa: BLE001
            message = str(error)
            print(f"[gemini:{model}] {message[:200]}")
            if "404" in message or "NOT_FOUND" in message:
                _bad_models.add(model)  # try the next model name
                continue
            if any(code in message for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "504", "DEADLINE_EXCEEDED")):
                continue  # busy or rate limited: try the next model
            return None  # anything else: use the fallback
    return None


GEMINI_DEADLINE = 30  # seconds before we give up and use the fallback
_pool = ThreadPoolExecutor(max_workers=4)
_gemini_paused_until = 0.0


def _ask_gemini(user_id: str, text: str):
    """Gemini with a hard deadline. After a timeout, skip Gemini for 60 s."""
    global _gemini_paused_until
    if time.time() < _gemini_paused_until:
        return None
    future = _pool.submit(_ask_gemini_slow, user_id, text)
    try:
        return future.result(timeout=GEMINI_DEADLINE)
    except FutureTimeout:
        print("[gemini] too slow, using the fallback for 60 s")
        _gemini_paused_until = time.time() + 60
        for old in [k for k in _chats if k[0] == user_id]:
            del _chats[old]
        return None
    except Exception as error:  # noqa: BLE001
        print(f"[gemini] {str(error)[:200]}")
        return None


# --- Photos --------------------------------------------------------------

def _get_client():
    global _client
    key = os.getenv("GEMINI_API_KEY")
    if genai is None or not key:
        return None
    if _client is None:
        _client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=20000))
    return _client


def _parse_flowers(text: str) -> list:
    """Catalog flower names found in the model's JSON answer (never anything else)."""
    try:
        data = json.loads(text.replace("```json", "").replace("```", "").strip())
        names = data.get("flowers") if isinstance(data, dict) else None
    except ValueError:
        return []
    if not isinstance(names, list):
        return []
    found = []
    for raw in names:
        name = _find_flower(str(raw))  # handles plurals ("girasoles") and typos
        if name and name not in found:
            found.append(name)
    return found[:3]


def _describe_photo_slow(image: bytes, mime: str):
    client = _get_client()
    if client is None:
        return None
    names = ", ".join(p.name for p in tools.catalog.in_stock("flor"))
    prompt = (f"Esta es la foto de un ramo de flores. Nuestro catálogo de flores: {names}. "
              "Dime cuáles de esas flores se parecen a las de la foto (máximo 3, la más "
              'visible primero). Responde solo JSON: {"flowers": ["nombre", ...]}')
    for model in MODELS:
        if model in _bad_models:
            continue
        try:
            response = client.models.generate_content(
                model=model,
                contents=[types.Part.from_bytes(data=image, mime_type=mime), prompt],
                config=types.GenerateContentConfig(response_mime_type="application/json"))
            return _parse_flowers(response.text or "")
        except Exception as error:  # noqa: BLE001
            message = str(error)
            print(f"[gemini-vision:{model}] {message[:200]}")
            if "404" in message or "NOT_FOUND" in message:
                _bad_models.add(model)
                continue
            if any(c in message for c in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED",
                                          "504", "DEADLINE_EXCEEDED")):
                continue
            return None
    return None


def _describe_photo(image: bytes, mime: str):
    """Flower names seen in the photo, or None (no key, slow, or error)."""
    global _gemini_paused_until
    if time.time() < _gemini_paused_until:
        return None
    future = _pool.submit(_describe_photo_slow, image, mime)
    try:
        return future.result(timeout=GEMINI_DEADLINE)
    except FutureTimeout:
        _gemini_paused_until = time.time() + 60
        return None
    except Exception as error:  # noqa: BLE001
        print(f"[gemini-vision] {str(error)[:200]}")
        return None


def handle_photo(user_id: str, image: bytes, mime: str = "image/jpeg", caption: str = "") -> str:
    """Customer sent a bouquet photo: find similar catalog flowers, then continue as a
    normal conversation (budget, quote, delivery) with the same agent and tools."""
    flowers = _describe_photo(image, mime)
    if not flowers:
        return ("No pude ver bien la foto 😅 ¿Me cuentas qué flores y colores te gustan, "
                "y tu presupuesto?")
    note = (f"[El cliente envió la foto de un ramo. Flores de nuestro catálogo que se parecen: "
            f"{' y '.join(flowers)}. Ofrece algo parecido (es una aproximación), y pregunta "
            "el presupuesto si no lo dio.]")
    return handle_message(user_id, f"{note} {caption}".strip())


# --- Fallback (no AI) ----------------------------------------------------

_pending = {}  # user_id -> quote waiting for "sí"
_last_flower = {}  # user_id -> last flower mentioned (e.g. from a photo)
_seen = set()


def _find_flower(text: str) -> str:
    words = re.findall(r"[a-záéíóúñ]+", text.lower())
    pairs = [" ".join(words[i:i + 2]) for i in range(len(words) - 1)]
    for candidate in pairs + words:
        if len(candidate) < 4:
            continue
        forms = [candidate]
        if candidate.endswith("es"):
            forms.append(candidate[:-2])
        if candidate.endswith("s"):
            forms.append(candidate[:-1])
        for form in forms:
            product = tools.catalog.find(form)
            if product is not None and product.kind == "flor":
                return product.name
    return ""


def _parse_when(text: str):
    today = date.today()
    if "pasado mañana" in text:
        day = today + timedelta(days=2)
    elif "hoy" in text:
        day = today
    else:
        day = today + timedelta(days=1)  # demo default: tomorrow
    hour = 18 if "noche" in text else 12 if "tarde" in text else 10
    return day.isoformat(), hour


def _fallback(user_id: str, text: str) -> str:
    t = text.lower().strip()

    if "humano" in t or "persona" in t:
        tools.notify_owner(f"{user_id} pidió hablar con una persona")
        return "Claro, ya le avisé a la dueña para que te atienda personalmente 💐"

    if user_id in _pending and re.search(r"\b(sí|si|confirmo|confirmar|ok|dale)\b", t):
        q = _pending.pop(user_id)
        result = tools.create_order(user_id[:8], q["quote_id"], q["date"], q["hour"])
        if result["created"]:
            return (f"Listo ✅ Pedido #{result['order_id']}: {result['description']}, "
                    f"entrega el {result['date_text']}, {result['window']} h. ¡Gracias!")
        return f"Ay, no pude crear el pedido: {result['reason']}"

    match = re.search(r"\$?\s*(\d{2,5})", t)
    flower = _find_flower(t)
    if not match:
        if flower:
            _last_flower[user_id] = flower
            return f"¡Qué bonito! Tengo {flower}. ¿De cuánto es tu presupuesto?"
        return ("Cuéntame qué flores te gustan y tu presupuesto, por ejemplo: "
                "'ramo de rosas rojas de $500 para mañana en la tarde'.")

    budget = float(match.group(1))
    flower = flower or _last_flower.get(user_id, "")
    bouquet = tools.make_bouquet(budget, flower)
    if not bouquet["possible"]:
        return "Con ese presupuesto no me alcanza para un ramo. ¿Subimos un poquito o probamos otra flor?"

    day, hour = _parse_when(t)
    slot_info = tools.check_delivery_slots(day, hour)
    windows = slot_info["windows"]
    if not windows:
        return "Ese día ya no tengo entregas en ese horario. ¿Probamos otro día u otra hora?"

    window = windows[0]
    _pending[user_id] = {"quote_id": bouquet["quote_id"], "date": day, "hour": window["start"]}
    return (f"Te armo: {bouquet['description']}. Entrega el {slot_info['date_text']} de {window['start']} a "
            f"{window['end']} h. ¿Confirmo el pedido? (responde 'sí')")


# --- Public entry point --------------------------------------------------

def _list_orders() -> str:
    upcoming = tools.orders.upcoming(10)
    if not upcoming:
        return "No hay pedidos todavía."
    lines = [f"#{o.id} · {o.date} {o.start_hour}h · {o.customer} · {o.description}"
             for o in upcoming]
    return "Próximas entregas:\n" + "\n".join(lines)


def handle_message(user_id: str, text: str) -> str:
    if text.strip().lower() in ("/pedidos", "pedidos"):
        return _list_orders()  # owner view

    reply = _ask_gemini(user_id, text)
    if reply:
        return reply

    first_time = user_id not in _seen
    _seen.add(user_id)
    answer = _fallback(user_id, text)
    return f"{GREETING}\n\n{answer}" if first_time else answer

# Flower Shop Agent 🌷
 
A virtual assistant for flower shops. A customer chats in Spanish ("ramo de rosas rojas de $500 para mañana en la tarde"), and the assistant builds a bouquet for the budget, checks delivery slots, and creates the order. It introduces itself as a virtual assistant and hands off to the owner when asked.
 
University project for Data Structures & Algorithms. The core is written from scratch (no libraries for the data structures), and an AI agent (Gemini function calling) uses that code as its tools.
 
## How it works
 
```
customer → chat (Gradio) → agent (Gemini + 5 tools) → data structures → reply
```
 
| Step | Tool | Data structure / algorithm |
|---|---|---|
| Understand what the customer typed (typos, accents, plurals) | `search_products` | **Trie** with Levenshtein fuzzy search |
| Look up price, stock, color | `search_products` | **Hash map** (id → product) |
| Build a bouquet for a budget | `make_bouquet` | **Greedy algorithm** (budget + stock constraints) |
| Find the next open delivery window | `check_delivery_slots` | **Binary search** over sorted windows |
| Show the florist what to prepare next | `create_order` | **Min-heap** ordered by delivery date and hour |
| Hand off to a person | `notify_owner` | |
 
Without a Gemini key the agent falls back to a keyword-based flow that uses the same tools, so the demo always runs.

## Features

- **Chat in Spanish** on the web (Gradio) or Telegram, powered by Gemini function calling.
- **Photo requests:** send a bouquet photo and the agent finds similar flowers from the catalog and quotes them.
- **Owner panel:** live order queue, stock and alerts (second tab of the web app).
- **Persistence:** orders, stock and delivery slots are saved in SQLite and survive restarts.
- **Keyword fallback:** if Gemini is down or slow, the same tools run without AI.
 
## Demo

![Chat with the agent](docs/demo-chat.png)
![Owner's order queue (/pedidos)](docs/demo-orders.png)

## Benchmarks
 
Own implementations vs. the naive approach (sample run; reproduce with `python -m benchmarks.bench`):
 
| Typo-tolerant search | Brute force | Trie |
|---|---|---|
| 1,000 products | 12.5 ms | 1.1 ms |
| 5,000 products | 67.5 ms | 2.0 ms |
| 20,000 products | 261 ms | 3.7 ms |
 
| Next open delivery window | Linear scan | Binary search |
|---|---|---|
| 1,000 windows | 4.2 µs | 0.15 µs |
| 100,000 windows | 429 µs | 0.33 µs |
 
![Benchmark](docs/benchmark.png)
 
## Run it
 
```
python -m venv .venv
.venv\Scripts\activate          # Windows (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```
 
Optional, for the AI agent: copy `.env.example` to `.env` and set `GEMINI_API_KEY` (free key at aistudio.google.com/apikey).
 
```
python -m src.channels.telegram_bot --web # chat at http://127.0.0.1:7860 with the telegram bot
python -m pytest                  # unit tests
python -m benchmarks.bench        # benchmarks + chart
```
 
In the chat, type `/pedidos` to see the owner's order queue.


 
## Project layout
 
```
src/dsa/        trie, catalog (hash map), bouquet builder, delivery slots, order heap
src/agent/      tools the AI can call + the agent loop
src/channels/   web chat (Telegram/WhatsApp would plug in here)
tests/          unit tests for every data structure
benchmarks/     brute force vs. own implementations
docs/           chart and project status notes
```
 
## Limitations and next steps
 
- Demo data and in-memory state: restarting resets stock and orders.
- Next: WhatsApp channel.
 
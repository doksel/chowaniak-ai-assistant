# Chowaniak AI Assistant

RAG chatbot demo built on public pages of chowaniak-school.pl. FastAPI + Ollama + ChromaDB, plus an embeddable chat widget.

## Run locally

```bash
ollama create qwen3-8b-16k -f Modelfile   # once: qwen3:8b with a 16k context
cp .env.example .env
uv run fastapi dev app/main.py
```

- API docs: http://127.0.0.1:8000/docs
- Widget demo page: http://127.0.0.1:8000/demo (`?lang=uk|ru|pl`)

## Embed the widget on any site

```html
<script src="https://<api-host>/widget.js" defer></script>
```

Optional attributes: `data-lang="uk|ru|pl"` (default: URL prefix `/uk`, `/ru`, then `<html lang>`), `data-position="left"`, `data-open="true"`, `data-api="https://<api-host>"`.
The widget has no dependencies, renders inside Shadow DOM (site CSS does not leak in) and treats model output as text (no `innerHTML`).

### Testing on a real https site while the model runs on your laptop

```bash
brew install cloudflared
cloudflared tunnel --url http://localhost:8000   # prints https://<random>.trycloudflare.com
```

Open `https://<random>.trycloudflare.com/demo`, drag the **Chowaniak chat** bookmarklet to the bookmarks bar, then open any site and click it.
Sites with a strict Content-Security-Policy block third-party scripts; there the bookmarklet does nothing.

CORS is open (`*`) for the demo. In production set `CORS_ORIGINS='["https://chowaniak-school.pl"]'` in `.env`.

## Quality

```bash
uv run pytest                              # unit tests, no Ollama needed
uv run python -m scripts.run_evals 3       # 22 eval cases × 3 runs against the real model
```

Evals check retrieval, that the answer cites the expected page, the answer language and must/must-not substrings.

## How an answer is built

1. `detect_language` (code, not the LLM) picks uk / ru / pl from the question; the widget's page language is the fallback.
2. The LLM router sends greetings, gibberish and off-topic messages to canned answers in that language.
3. Top-8 chunks from Chroma → LLM returns JSON `{answer, sources: [numbers], answered_from_sources}`.
4. An answer with no cited source is not trusted: the code appends the manager's contact.

## Roadmap

- [ ] `/lead` endpoint: name + phone + RODO consent → Telegram/email to manager
- [ ] Conversation history (multi-turn)
- [ ] Streaming answers in the widget
- [ ] Cloud LLM + pgvector for deployment

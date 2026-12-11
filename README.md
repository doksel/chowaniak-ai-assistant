# Chowaniak AI Assistant

A RAG chatbot for the website of a language school in Kraków ([chowaniak-school.pl](https://chowaniak-school.pl/uk)). It answers questions about Polish courses, state and TELC exams, university admissions and sworn translations in Ukrainian, Russian and Polish. You add it to any site with one script tag.

> Portfolio demo built on the school's public pages. It is not a commissioned project.

![Widget demo](docs/widget-demo.gif)
<!-- TODO: record a 10-15 s gif: open the widget, click an FAQ chip, show the answer with sources -->

**Stack:** Python 3.12 · FastAPI · Groq (`gpt-oss-120b`) or Ollama (`qwen3:8b`) · Ollama `embeddinggemma` · ChromaDB · vanilla JS widget · uv · pytest · GitHub Actions

## Architecture

```mermaid
flowchart LR
    Q[Question + page language] --> L[detect_language<br/>code]
    L --> R{LLM router<br/>JSON intent}
    R -- greeting / off_topic / unclear --> F[Canned answer<br/>in uk/ru/pl]
    R -- question --> S[Chroma top-8<br/>embeddinggemma]
    S --> G[LLM answer<br/>JSON: answer, sources, answered_from_sources]
    G --> C[Code: map source numbers to URLs,<br/>no sources = not grounded = add manager contact]
    C --> W[Widget]
```

The main design rule is that **anything deterministic lives in code, not in the prompt.**

| Concern | Where | Why |
|---|---|---|
| Answer language | `app/language.py` (letters + frequent words; page language as fallback) | the 8B model answered Polish questions in Russian |
| Citations | LLM returns `sources: [n]` as a JSON field; the code maps numbers to URLs | inline `[n]` markers disappeared after the switch to JSON output |
| "Ask a manager" | the code appends the contact when the answer cites no source | the model confidently said "no Japanese course" with `answered_from_sources=true` |
| Greetings / gibberish | router + canned answers | vector search always returns top-k, so "string" got a summary of the terms of service |
| Third-party errors | wrapped in `app/errors.py`, mapped to 503/502 without details | internal hostnames must not leak to the browser |

## Evaluation

There are 22 cases in `evals/dataset.json`: facts, dates, multilingual, "not on the site" and off-topic. Each case checks four things: retrieval hit, a citation of the expected page, the answer language, and must / must-not substrings.

```bash
uv run python -m scripts.run_evals 1     # temperature 0: repeated runs are identical
```

| Step | Answers | Notes |
|---|---|---|
| Old checks (substrings only, 20 cases) | 19/20 | looked fine, but hid missing citations and wrong language |
| Stricter checks: citation + language, 22 cases | 15/22 | found 4 failure classes, one of them an over-strict case in the eval itself |
| Prompt: copy contact details verbatim | 18/22 | phones are no longer summarised as "call one of our numbers" |
| Prompt: keep Polish proper names in Latin | 18/22 | no effect ("ul. Велополье" stays), reverted |
| `missing` field instead of `answered_from_sources` flag | _not measured on qwen3_ | switched to Groq before this run |
| **Groq `gpt-oss-120b`**, same prompt and retrieval | **19/22** | fixed the transliteration, exam documents and partial-answer cases; new failures: router sent "zerówka" to off-topic, phone written with narrow no-break spaces |
| Router "when in doubt → question" + unicode space normalization (Groq) | **21/22** | 0 false manager contacts; only adult-course-pl cites the exam page instead of the course page |

Known open issues:
- In Russian answers the model transliterates the street name (ul. Wielopole → ул. Велополье). A prompt rule did not help.
- Retrieval: general course prices for adults (`polski-dla-doroslych-3`) rank 7–9, below the exam-prep prices. Next step: a reranker or hybrid BM25 + vector search.
- The model sometimes cites a closely related page, for example university documents when the question is about exam documents.

### Latency

| Model | top_k | Prompt tokens | LLM time | Answers |
|---|---|---|---|---|
| qwen3:8b (Ollama, MacBook) | 8 | 4.3k | 28 s | 18/22 |
| qwen3:8b (Ollama, MacBook) | 5 | 2.8k | 18.5 s | 18/22, but breaks adult course prices |
| gpt-oss-120b (Groq free tier) | 8 | 3.4k | 1.2 s (without rate-limit wait) | 21/22 |

On the Groq free tier (8k tokens/min) the eval run is throttled after the first two questions. `run_evals` reports `rate_limit_wait_s` separately, so the table shows model time and not time spent queueing.

On qwen3:8b, thinking is off (about 100 completion tokens per answer) and almost all the time goes to prompt processing, so streaming would barely help on a laptop. A hosted model removes that bottleneck. The default stays at top_k 8, because a wrong price is worse than a slow answer.

## Run locally

The demo uses **Groq** (`openai/gpt-oss-120b`, free tier) for the LLM and a local **Ollama** for embeddings. The provider is one line in `.env`: `LLM_PROVIDER=groq|gemini|ollama|anthropic` picks a preset from `app/config.py`, and any `LLM_*` variable overrides it. Groq, Gemini and Ollama share one OpenAI-compatible client; Claude goes through the native `anthropic` SDK behind the same `complete()` function.

```bash
ollama pull embeddinggemma
cp .env.example .env          # put your key into GROQ_API_KEY, GEMINI_API_KEY or ANTHROPIC_API_KEY (never commit .env)
uv run fastapi dev app/main.py
```

- API docs: http://127.0.0.1:8000/docs
- Widget demo: http://127.0.0.1:8000/demo (`?lang=uk|ru|pl`)
- Tests: `uv run pytest` (no Ollama or API key needed; also runs in CI)

Groq free tier (check your account's limits page): about 8k tokens/min and 200k tokens/day. One answer uses about 5k tokens, so expect 1–2 answers per minute. The SDK retries on 429 using `retry-after`.

Fully local alternative: `ollama create qwen3-8b-16k -f Modelfile` (qwen3:8b with a 16k context; otherwise Ollama silently truncates to 4k), then set `LLM_PROVIDER=ollama`. `launchctl setenv OLLAMA_KEEP_ALIVE 1h && brew services restart ollama` keeps the model loaded between questions.

## Embed the widget

```html
<script src="https://<api-host>/widget.js" data-lang="uk" defer></script>
```

| Attribute | Values | Default |
|---|---|---|
| `data-lang` | `uk` / `ru` / `pl` | URL prefix `/uk`, `/ru`, then `<html lang>`, then `uk` |
| `data-position` | `left` / `right` | `right` |
| `data-open` | `true` | closed |
| `data-api` | API origin | origin of the script |

The widget has no dependencies. It renders in Shadow DOM so site CSS cannot break it, and treats model output as text, never `innerHTML`. It shows a static greeting, FAQ chips, call and register buttons and sources as links, and keeps history in `sessionStorage`.

To test it on a real https site while the model runs on your laptop:

```bash
brew install cloudflared
cloudflared tunnel --url http://localhost:8000   # prints https://<random>.trycloudflare.com
```

Open `https://<random>.trycloudflare.com/demo`, drag the **Chowaniak chat** bookmarklet to the bookmarks bar, then click it on any site. Sites with a strict Content-Security-Policy block it.

CORS is open (`*`) for the demo. In production, set `CORS_ORIGINS='["https://chowaniak-school.pl"]'`.

## Data pipeline

```bash
uv run python -m scripts.fetch_pages && uv run python -m scripts.extract_text \
  && uv run python -m scripts.chunk_pages && uv run python -m scripts.index_chunks
```

The pipeline takes about 26 pages from the sitemap, skipping news and individual university pages, keeps `<main>` only, splits it into 1000-character chunks with 200 overlap (235 chunks) and rebuilds the Chroma index from scratch.

## Roadmap

- [ ] Reranker / hybrid search for course prices
- [ ] Hosted LLM (Claude Haiku) behind the same `complete()`, with a quality / latency / cost table
- [ ] Log unanswered questions as a report for the school: "what people ask that the site doesn't say"
- [ ] `/lead`: name + phone + RODO consent → manager (Telegram / e-mail)
- [ ] Multi-turn history, streaming

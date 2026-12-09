# Eval cases

1. "Ile kosztuje kurs polskiego dla dorosłych?" → expected chunk `polski-dla-doroslych-3`. Rank 9 at top-k=3 (2026-12-02). Competes with exam-prep course prices.
2. "Коли найближчий державний іспит?" → depends on today's date. Site shows 5–6 Dec 2026 (card, "no places") and "next exam 6–7 March 2027". On 2026-12-02 qwen3-8b-16k answered March 2027 [2] — acceptable; ideal answer mentions both.
3. "Як з вами зв'язатися?" → `contacts-0` wins over `regulamin-10` by only 0.006 (dilution from regulations).
4. "Скільки коштує присяжний переклад паспорта?" → if a price is not in sources, must NOT guess. With truncated prompt qwen3 said "можна припустити..."; with 16k ctx it gave personal-documents price with citation [2] (to verify).
5. Silent truncation: Ollama default num_ctx=4096 cut the RAG prompt (prompt_tokens == 4096 exactly), so system prompt rules were lost. Fixed with Modelfile `qwen3-8b-16k` (num_ctx 16384).
6. "Ile kosztuje kurs polskiego dla dorosłych?" (qwen3-8b-16k): "5 zajęć po 60 zł (249 zł)" — 60 minutes turned into 60 zł (faithfulness error). Also presents exam-prep prices as general adult course prices.
7. "string" (Swagger default) → bot answered about contract termination from `regulamin`. Vector search always returns top-k; no relevance gate. Expected: ask to rephrase. Category: off-topic / nonsense input.
8. "Скільки коштує іспит B1?" — 1 of 4 runs (temperature 0.2) added "≈600–650 злотих [2]": invented currency conversion with a fake citation. Nondeterminism, not regression. Set temperature=0; evals must run multiple times.
9. "Чи є у вас курси японської мови?" — qwen3-8b-16k sets answered_from_sources=true ("we don't offer it" counted as answered from sources). Clarifying the flag definition in the prompt had no effect → limit of the small model; next: model comparison.
import asyncio
import json
import re
import sys
import time
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from app.config import settings
from app.errors import AIServiceError
from app.language import detect_language
from app.rag import answer

DATASET_PATH = Path("evals/dataset.json")
RESULTS_DIR = Path("evals/results")
URL_PATTERN = re.compile(r"https?://\S+")


def page_matches(url: str, page: str) -> bool:
    return url.rstrip("/").endswith("/" + page)


def retrieval_hit(case: dict, chunks: list[dict]) -> bool | None:
    if case["expected_page"] is None:
        return None  # для off-topic правильной страницы нет
    return any(page_matches(chunk["url"], case["expected_page"]) for chunk in chunks)


def citation_hit(case: dict, sources: list[dict]) -> bool | None:
    """Ответ на вопрос «по фактам» должен ссылаться на правильную страницу — иначе в виджете нет источника."""
    if case["expected_page"] is None or case["category"] == "not_in_sources":
        return None
    return any(page_matches(source["url"], case["expected_page"]) for source in sources)


def language_ok(case: dict, text: str) -> bool:
    # Эвристика: ссылки убираем (в них польские слова). Если язык ответа не определяется — не штрафуем.
    detected = detect_language(URL_PATTERN.sub("", text), fallback=case["language"])
    return detected == case["language"]


def answer_problems(case: dict, text: str) -> list[str]:
    lowered = text.casefold()
    problems = [f"missing '{s}'" for s in case["must_include"] if s.casefold() not in lowered]

    if case["must_include_any"] and not any(s.casefold() in lowered for s in case["must_include_any"]):
        problems.append(f"none of {case['must_include_any']}")

    problems += [f"forbidden '{s}'" for s in case["must_not_include"] if s.casefold() in lowered]
    return problems


async def run_case(case: dict) -> dict:
    started = time.perf_counter()
    try:
        # кейсы с датами фиксируют «сегодня», чтобы результат не менялся со временем
        today = date.fromisoformat(case["today"]) if case.get("today") else None
        result = await answer(case["question"], today=today)
    except AIServiceError as error:  # один упавший запрос (например, 429) не должен ронять весь прогон
        print(f"  ! {case['id']}: {error}", flush=True)
        result = {"answer": f"ERROR: {error}", "sources": [], "chunks": [], "answered_from_sources": None}
    seconds = time.perf_counter() - started

    problems = answer_problems(case, result["answer"])
    cited = citation_hit(case, result["sources"])
    lang_ok = language_ok(case, result["answer"])
    if cited is False:
        problems.append("no citation of expected page")
    if not lang_ok:
        problems.append(f"wrong language (expected {case['language']})")

    return {
        "id": case["id"],
        "category": case["category"],
        "retrieval_hit": retrieval_hit(case, result["chunks"]),
        "citation_hit": cited,
        "language_ok": lang_ok,
        "answer_ok": not problems,
        "problems": problems,
        "answer": result["answer"],
        "sources": [source["url"] for source in result["sources"]],
        "answered_from_sources": result.get("answered_from_sources"),
        "seconds": round(seconds, 2),
        "timings": {key: round(value, 2) for key, value in result.get("timings", {}).items()},
    }


def mark(value: bool | None) -> str:
    return "  -" if value is None else ("  ✓" if value else "  ✗")


def ratio(values: list[bool | None]) -> str:
    known = [v for v in values if v is not None]
    return f"{sum(known)}/{len(known)}" if known else "-"


def print_report(results: list[dict]) -> None:
    print(f"\n{'retr':>4} {'cite':>4} {'lang':>4} {'ok':>4}  case")
    for r in results:
        print(
            f"{mark(r['retrieval_hit'])} {mark(r['citation_hit'])} {mark(r['language_ok'])} {mark(r['answer_ok'])}"
            f"  {r['id']} ({r['seconds']}s)  {'; '.join(r['problems'])}"
        )

    by_category: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_category[r["category"]].append(r)

    print(f"\n{'category':16} {'retrieval':>10} {'citation':>9} {'language':>9} {'answer':>8}")
    for category, items in sorted(by_category.items()):
        print(
            f"{category:16} {ratio([r['retrieval_hit'] for r in items]):>10} {ratio([r['citation_hit'] for r in items]):>9}"
            f" {ratio([r['language_ok'] for r in items]):>9} {ratio([r['answer_ok'] for r in items]):>8}"
        )
    print(
        f"{'TOTAL':16} {ratio([r['retrieval_hit'] for r in results]):>10} {ratio([r['citation_hit'] for r in results]):>9}"
        f" {ratio([r['language_ok'] for r in results]):>9} {ratio([r['answer_ok'] for r in results]):>8}"
    )

    latencies = [r["seconds"] for r in results]
    print(
        f"\nModel: {settings.llm_provider} / {settings.llm_model}  top_k {settings.rag_top_k}"
        f"  avg latency {sum(latencies) / len(latencies):.1f}s  max {max(latencies):.1f}s"
    )
    print_latency_breakdown(results)
    print_contact_overuse(results)


def print_contact_overuse(results: list[dict]) -> None:
    """Контакт менеджера на вопросах, где ответ есть на сайте, — лишний. Ловим, если правило grounding слишком строгое."""
    flagged = [r["id"] for r in results if r["category"] in ("fact", "date", "multilingual") and r["answered_from_sources"] is False]
    print(f"manager contact on answerable questions: {len(flagged)}  {' '.join(flagged)}")


def print_latency_breakdown(results: list[dict]) -> None:
    """Где тратится время в RAG-ответах: router / search / LLM и сколько токенов на входе и выходе."""
    rag_timings = [r["timings"] for r in results if "llm_s" in r["timings"]]
    if not rag_timings:
        return
    keys = ["router_s", "search_s", "llm_s", "rate_limit_wait_s", "prompt_tokens", "completion_tokens"]
    averages = {key: sum(t.get(key, 0) for t in rag_timings) / len(rag_timings) for key in keys}
    print("avg per RAG answer: " + "  ".join(f"{key} {value:.1f}" for key, value in averages.items()))
    # llm_s включает ожидание 429; чистая скорость модели — без него (router тоже мог ждать, это в router_s)
    print(f"avg LLM time without rate-limit wait: {averages['llm_s'] - averages['rate_limit_wait_s']:.1f}s")


async def main(runs: int) -> None:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    results = []
    for run in range(1, runs + 1):
        for case in cases:
            print(f"run {run}/{runs}  {case['id']}", flush=True)
            results.append(await run_case(case))

    print_report(results)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    model_slug = settings.llm_model.replace("/", "_")  # "openai/gpt-oss-120b" иначе станет подпапкой
    path = RESULTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{model_slug}.json"
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved → {path}")


if __name__ == "__main__":
    asyncio.run(main(runs=int(sys.argv[1]) if len(sys.argv) > 1 else 1))

import asyncio
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.rag import answer

DATASET_PATH = Path("evals/dataset.json")
RESULTS_DIR = Path("evals/results")


def retrieval_hit(case: dict, chunks: list[dict]) -> bool | None:
    if case["expected_page"] is None:
        return None  # для off-topic правильной страницы нет
    return any(chunk["url"].rstrip("/").endswith("/" + case["expected_page"]) for chunk in chunks)


def answer_problems(case: dict, text: str) -> list[str]:
    lowered = text.casefold()
    problems = [f"missing '{s}'" for s in case["must_include"] if s.casefold() not in lowered]

    if case["must_include_any"] and not any(s.casefold() in lowered for s in case["must_include_any"]):
        problems.append(f"none of {case['must_include_any']}")

    problems += [f"forbidden '{s}'" for s in case["must_not_include"] if s.casefold() in lowered]
    return problems


async def run_case(case: dict) -> dict:
    result = await answer(case["question"])
    problems = answer_problems(case, result["answer"])
    return {
        "id": case["id"],
        "category": case["category"],
        "retrieval_hit": retrieval_hit(case, result["chunks"]),
        "answer_ok": not problems,
        "problems": problems,
        "answer": result["answer"],
        "answered_from_sources": result.get("answered_from_sources"),
    }


def mark(value: bool | None) -> str:
    return "  -" if value is None else ("  ✓" if value else "  ✗")


def print_report(results: list[dict]) -> None:
    print(f"\n{'retr':>4} {'ans':>4}  case")
    for r in results:
        print(f"{mark(r['retrieval_hit'])} {mark(r['answer_ok'])}  {r['id']}  {'; '.join(r['problems'])}")

    by_category: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_category[r["category"]].append(r)

    print(f"\n{'category':16} {'retrieval':>10} {'answer':>8}")
    for category, items in sorted(by_category.items()):
        retrieval = [r["retrieval_hit"] for r in items if r["retrieval_hit"] is not None]
        retrieval_text = f"{sum(retrieval)}/{len(retrieval)}" if retrieval else "-"
        print(f"{category:16} {retrieval_text:>10} {sum(r['answer_ok'] for r in items):>5}/{len(items)}")

    total_retrieval = [r["retrieval_hit"] for r in results if r["retrieval_hit"] is not None]
    print(f"{'TOTAL':16} {sum(total_retrieval):>7}/{len(total_retrieval)} {sum(r['answer_ok'] for r in results):>5}/{len(results)}")


async def main(runs: int) -> None:
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    results = []
    for run in range(1, runs + 1):
        for case in cases:
            print(f"run {run}/{runs}  {case['id']}", flush=True)
            results.append(await run_case(case))

    print_report(results)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / f"{datetime.now():%Y%m%d-%H%M%S}-{settings.llm_model}.json"
    path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved → {path}")


if __name__ == "__main__":
    asyncio.run(main(runs=int(sys.argv[1]) if len(sys.argv) > 1 else 1))
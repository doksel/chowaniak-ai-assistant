import asyncio
import sys

from app.rag import answer


async def main(question: str) -> None:
    result = await answer(question)
    print(result["answer"])
    print(f"\nLanguage: {result['language']}  answered_from_sources: {result.get('answered_from_sources')}")
    print("Cited:")
    for source in result["sources"]:
        print(f"  {source['url']}")
    print("\nRetrieved:")
    for number, chunk in enumerate(result["chunks"], start=1):
        print(f"  [{number}] {chunk['id']}")


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:])))
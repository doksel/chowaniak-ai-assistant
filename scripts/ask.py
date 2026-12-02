import asyncio
import sys

from app.rag import answer


async def main(question: str) -> None:
    result = await answer(question)
    print(result["answer"])
    print("\nSources:")
    for number, chunk in enumerate(result["sources"], start=1):
        print(f"  [{number}] {chunk['id']}")


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:])))
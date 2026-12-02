from app.search import search

QUESTIONS = [
    "Скільки коштує іспит B1?",
    "Які документи потрібні на іспит?",
    "Коли найближчий державний іспит?",
    "Як з вами зв'язатися?",
    "Сколько стоит присяжный перевод?",
    "Ile kosztuje kurs polskiego dla dorosłych?",
]

if __name__ == "__main__":
    for question in QUESTIONS:
        print(f"\n### {question}")
        for result in search(question):
            preview = result["text"][:100].replace("\n", " ")
            print(f"  {result['distance']:.3f}  [{result['id']}]  {preview}")

def find_rank(question: str, target_id: str, limit: int = 20) -> None:
    results = search(question, limit=limit)
    ids = [result["id"] for result in results]
    rank = ids.index(target_id) + 1 if target_id in ids else None
    print(f"{rank or f'>{limit}':>4}  {question}")

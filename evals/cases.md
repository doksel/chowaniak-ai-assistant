# Eval cases

1. "Ile kosztuje kurs polskiego dla dorosłych?" → expected chunk `polski-dla-doroslych-3`. Rank 9 at top-k=3 (2026-12-02). Competes with exam-prep course prices.
2. "Коли найближчий державний іспит?" → answer must depend on today's date. Site has a stale card "5–6 грудня 2026" vs schedule starting March 2027.
3. "Як з вами зв'язатися?" → `contacts-0` wins over `regulamin-10` by only 0.006 (dilution from regulations).

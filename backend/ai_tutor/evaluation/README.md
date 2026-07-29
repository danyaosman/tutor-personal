# Syrian Arabic RAG evaluation

The starter dataset contains 36 answerable Grade 12 biology questions and four
questions that the tutor should refuse because they are unsupported.

Before treating a report as a curriculum benchmark:

1. Upload the exact Syrian Ministry textbook edition to a course.
2. Mark it as an `Official textbook` and fill in its year and edition.
3. Review the expected Arabic terms against that edition.
4. Add `expected_pages` for questions whose source page is known.

Run the evaluation from the backend directory:

```powershell
python manage.py evaluate_syrian_rag --course-id 2
```

Save the detailed JSON report:

```powershell
python manage.py evaluate_syrian_rag --course-id 2 --output reports\biology-rag.json
```

The report measures retrieval rate, expected-term recall, refusal accuracy,
source/page matches, and retrieval latency. It evaluates retrieval rather than
the wording quality of the final AI answer.

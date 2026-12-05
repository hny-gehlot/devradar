# DevRadar v0.6 — Content-based recommendations

Run from backend with the existing virtual environment and ML requirements installed:

```
python -m pytest -q
```

`GET /api/recommendations?language=Python&skills=pandas&interests=testing` ranks the same recent GitHub issue search sample as Opportunities. The existing GitHub cache is reused; profile text is not sent to GitHub. TF-IDF is fitted on the current candidate documents; cosine similarity compares the user's technical words to each issue. Results with no overlap are omitted. The displayed terms are the top weighted shared features. The score is not a probability or a measure of issue difficulty. Results are relative to a sample of up to 20 recent issues and may change as the sample changes. Availability should be checked on GitHub. No private data should be entered; the profile is a local API query string and may appear in server logs. This does not modify the saved response model or PostgreSQL database. No recommendation relevance benchmark yet; tests use synthetic documents and mocked API responses.

Frontend: select Recommendations, enter a language and skills, submit, verify matches or explicit no-match state. Check existing Response insights and themes, then run `npm run build` and `npm run lint` from frontend.

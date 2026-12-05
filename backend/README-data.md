# DevRadar historical data pilot

From backend/ with the existing virtual environment activated:

    python -m pip install -r requirements-data.txt
    psql -X -d devradar -v ON_ERROR_STOP=1 -f schema.sql
    python -m pytest -q
    python collect_history.py

Verify: `psql -X -d devradar -P pager=off -c "SELECT response_within_7d, count(*) FROM issues GROUP BY 1;"`

The default pilot samples up to eight issues per repository in four selected Python projects, from 90 to eight days ago, newest first. It saves public metadata, not comment text or usernames. A response is a comment by an OWNER, MEMBER or COLLABORATOR other than the issue author, excluding recognized bots, within seven days after issue creation. Association is a proxy for team membership, not verified individual maintainer status at the historical timestamp. Deleted or edited content and changed associations may affect retrospective labels. Incomplete comment histories are skipped. The script is repeatable, updating issue records by GitHub ID and saving repository snapshots at actual collection time. Snapshot metrics and response-derived fields are not valid creation-time predictors. Current issue titles may have been edited; do not assume they are historical features. No ML model is trained yet. The pilot is not a representative sample and is too small for reliable evaluation. Later collection should use more repositories and multiple date windows, with a chronological split and leakage safeguards.

Optional environment variables: DATABASE_URL (defaults to local socket dbname=devradar), GITHUB_TOKEN (public metadata read access only). Do not commit tokens. The existing dashboard remains unchanged. If rate-limited, stop and retry after the limit resets; successfully saved rows remain in PostgreSQL. The script records failed runs. Do not count repeated collection as new unique training examples.

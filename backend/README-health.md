# Repository health (v0.7)

This read-only public GitHub repository inspector uses `GET /api/repository-health?repository=pallets/flask`. It requests repository metadata and bounded samples of default-branch commits (last 30 days, up to 100), recent issue/PR entries (up to 100, PRs excluded from issue metrics), and releases (up to 10). The API marks pagination, distinguishes missing resources from empty results, and caches results in two-minute buckets. It uses the backend's optional GITHUB_TOKEN environment variable; never commit credentials. No new dependencies or schema changes.

Metrics are descriptive, not a validated health score. Closure share is a sample proportion; closed issues may not be fixed. Median closure time covers sampled closed issues with valid timestamps only. Linked author counts may include bots and omit unlinked authors. Release dates cover the returned published release sample, not all tags or package releases. A public-only metadata check prevents returning private repository data.

Run `python -m pytest -q` from backend. Test the API with a real public repository, then open Repository health in the React sidebar. Check a second repository and an invalid name. Verify `npm run build` and `npm run lint` before committing. Mocked tests do not establish live network availability.

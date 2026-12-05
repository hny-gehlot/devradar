# Watchlist v0.8
Save or remove public repository names from Overview, Explore, Repository health or Watchlist. The watchlist is local to the browser and origin, capped at 100 entries; it does not sync devices, send alerts, or store live statistics. Manual entries are not verified until the user analyses them. Analyse opens Repository health with the saved name filled in; click Analyse repository to retrieve live data. Storage failures are shown in the UI. No backend changes or dependencies.

Run `node --test tests/watchlist.test.mjs`, `npm run build`, and `npm run lint` from frontend. Verify saving, duplicate prevention, navigation, refresh persistence, removal, and light/dark mode in the browser.

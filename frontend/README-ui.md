# Aurora UI v1.1

Frontend-only update, compatible with the v1.0 recommendation backend and v0.9 forecasts. No dependencies added. Replace `src/App.jsx`, `src/App.css`, `src/index.css`, `src/Forecasts.jsx` and `index.html`; add `src/Navigation.jsx` and `public/devradar.svg`. Keep all other components, tests and package files.

- Floating sidebar with inline vector navigation icons and mobile menu.
- Quick page navigation: Cmd/Ctrl+K, search, Enter, Tab, Escape. This searches app pages, not GitHub.
- Light, dark and system appearance with early theme initialization and saved preferences.
- Overview shortcuts and refined surfaces, typography, controls and focus styles.
- Download chart readout: hover/click a week or use the keyboard-accessible range input to inspect exact historical/forecast values. No new forecasts or model changes.
- Browser title and custom radar favicon.

Verification in frontend: `node --test tests/watchlist.test.mjs`, `npm run build`, `npm run lint`. Verify all pages, light/dark/system and refresh, keyboard navigation, mobile menu, and chart hover/range. No backend restart needed.

Watchlist still uses local browser storage. This update does not introduce accounts, remote storage or change backend data. Actual browser rendering and Vite/ESLint verification must be performed in the installed app.

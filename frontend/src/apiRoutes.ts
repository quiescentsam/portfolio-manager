/** Every backend route the API client calls. Vite proxies these to the backend in dev. Keep in step with api.ts; proxy.test.ts checks it. */
export const API_PREFIXES = [
  "/demo",
  "/fx-rates",
  "/health",
  "/portfolios",
  "/securities",
  "/settings",
  "/strategies",
  "/transactions",
  "/watchlist",
];

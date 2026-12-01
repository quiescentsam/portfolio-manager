import { describe, expect, it } from "vitest";
import { API_PREFIXES } from "./apiRoutes";

// The API client's source, loaded as text by Vite so no Node typings are needed.
const apiSource = import.meta.glob("./api.ts", { query: "?raw", import: "default", eager: true }) as Record<string, string>;

describe("dev proxy routes", () => {
  it("covers every route the API client calls", () => {
    const source = Object.values(apiSource)[0];
    const used = new Set([...source.matchAll(/["`](\/[a-z-]+)/g)].map((m) => m[1]));
    expect(used.size).toBeGreaterThan(0);
    for (const prefix of used) {
      expect(API_PREFIXES, `${prefix} is called by api.ts but not proxied`).toContain(prefix);
    }
  });
});

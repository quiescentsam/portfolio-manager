import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { PriceRefresh } from "./PriceRefresh";
import type { QuoteRow } from "./types";

const quotes: QuoteRow[] = [
  {
    symbol: "AAPL",
    close: 120,
    as_of: "2026-06-01T10:00:00",
    next_update: "2026-06-01T11:00:00",
    interval_minutes: 60,
    shared_with: 2,
  },
];

describe("PriceRefresh", () => {
  it("shows each held symbol once, with how many portfolios share it", () => {
    render(<PriceRefresh portfolioId={1} schedule="daily" quotes={quotes} onChanged={() => {}} />);
    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("120.00")).toBeInTheDocument();
    expect(screen.getByText("2 portfolios")).toBeInTheDocument();
  });

  it("saves the chosen schedule and tells the page to reload", async () => {
    const save = vi.spyOn(api, "setPriceRefresh").mockResolvedValue({ price_refresh: "hourly", minutes: 60 });
    const onChanged = vi.fn();
    render(<PriceRefresh portfolioId={7} schedule="daily" quotes={[]} onChanged={onChanged} />);
    await userEvent.selectOptions(screen.getByLabelText(/update prices/i), "hourly");
    await userEvent.click(screen.getByRole("button", { name: /save schedule/i }));
    expect(save).toHaveBeenCalledWith(7, "hourly");
    expect(onChanged).toHaveBeenCalled();
  });

  it("says when there are no held symbols", () => {
    render(<PriceRefresh portfolioId={1} schedule="daily" quotes={[]} onChanged={() => {}} />);
    expect(screen.getByText(/no held symbols/i)).toBeInTheDocument();
  });
});

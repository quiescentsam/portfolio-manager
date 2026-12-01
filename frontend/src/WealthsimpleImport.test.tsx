import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { CreatePortfolioForm } from "./CreatePortfolioForm";

describe("creating a portfolio from a Wealthsimple report", () => {
  it("offers the import as a second way to start, and keeps the blank form", async () => {
    vi.spyOn(api, "listStrategies").mockResolvedValue([]);
    render(<CreatePortfolioForm onCreated={() => {}} onCancel={() => {}} />);
    expect(screen.getByRole("button", { name: "Blank portfolio" })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: "Import from Wealthsimple" }));
    expect(screen.getByLabelText(/holdings report/i)).toBeInTheDocument();
    expect(screen.queryByLabelText(/starting cash/i)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Blank portfolio" }));
    expect(screen.getByLabelText(/starting cash/i)).toBeInTheDocument();
  });

  it("does not allow an import until a readable report is chosen", async () => {
    vi.spyOn(api, "listStrategies").mockResolvedValue([]);
    render(<CreatePortfolioForm onCreated={() => {}} onCancel={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Import from Wealthsimple" }));
    await userEvent.type(screen.getByLabelText(/^name$/i), "Imported");
    expect(screen.getByRole("button", { name: "Import portfolio" })).toBeDisabled();
  });
});

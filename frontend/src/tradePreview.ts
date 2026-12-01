export interface TradeInput {
  side: "BUY" | "SELL";
  quantity: number;
  price: number;
  fee: number;
  heldQty: number;
  avgCost: number;
  cash: number;
}

export interface TradePreview {
  errors: string[];
  after: { quantity: number; cash: number; avgCost: number; realized: number | null };
}

const fmt = (n: number) => n.toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** What a trade would do to the holding and cash. Pure: no network, no state. */
export function previewTrade(t: TradeInput): TradePreview {
  const errors: string[] = [];
  if (!(t.quantity > 0) || !(t.price > 0)) errors.push("Enter a quantity and price above zero.");
  if (t.fee < 0) errors.push("Fees cannot be negative.");

  if (t.side === "BUY") {
    const cost = t.quantity * t.price + t.fee;
    if (cost > t.cash + 1e-9) errors.push(`Insufficient cash: need ${fmt(cost)}, have ${fmt(t.cash)}.`);
    const newQty = t.heldQty + t.quantity;
    const avg = newQty > 0 ? (t.heldQty * t.avgCost + t.quantity * t.price + t.fee) / newQty : 0;
    return { errors, after: { quantity: newQty, cash: t.cash - cost, avgCost: avg, realized: null } };
  }

  if (t.quantity > t.heldQty + 1e-9) {
    errors.push(`You hold ${t.heldQty} and cannot sell ${t.quantity}.`);
  }
  const realized = (t.price - t.avgCost) * t.quantity - t.fee;
  return {
    errors,
    after: {
      quantity: Math.max(0, t.heldQty - t.quantity),
      cash: t.cash + t.quantity * t.price - t.fee,
      avgCost: t.avgCost,
      realized,
    },
  };
}

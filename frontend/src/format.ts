// When amounts are hidden, every money and percent value shows as a mask.
let hidden = false;

export function setHidden(value: boolean): void {
  hidden = value;
}

const formatted = (n: number) => n.toLocaleString("en-CA", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const money = (n: number) => (hidden ? "•••" : formatted(n));

/** Amount with its currency code, for forms, totals and exports. */
export const moneyCcy = (n: number, ccy: string) => (hidden ? "•••" : `${formatted(n)} ${ccy}`);

export const percent = (n: number) => {
  if (hidden) return "•••";
  const rounded = Math.round(n * 100) / 100;
  return `${(Object.is(rounded, -0) || rounded === 0 ? 0 : rounded).toFixed(2)}%`;
};

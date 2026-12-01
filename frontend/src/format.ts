export const money = (n: number) =>
  n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const percent = (n: number) => {
  const rounded = Math.round(n * 100) / 100;
  return `${(Object.is(rounded, -0) || rounded === 0 ? 0 : rounded).toFixed(2)}%`;
};

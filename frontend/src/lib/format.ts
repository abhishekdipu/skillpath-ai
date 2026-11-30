/** "2026-12-07" -> "07 Dec" (UI dates are ISO strings from the API). */
export const fmtDate = (d?: string | null) =>
  d ? new Date(d + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short" }) : "–";

export const signed = (n: number) => `${n >= 0 ? "+" : ""}${n}`;

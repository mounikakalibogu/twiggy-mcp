const AMOUNT = "(?:₹|rs\\.?|inr)?\\s*(\\d[\\d,]*)";
const LIMITS = [
  new RegExp(`(?:under|below|within|less than|max(?:imum)?|up ?to|at most|budget(?: is| of)?)\\s*${AMOUNT}(?!\\s*(?:min|km))`, "gi"),
  new RegExp(`${AMOUNT}\\s*(?:rs|rupees|rupaye|rupay|रुपये|रुपए)?\\s*(?:ke andar|ke under|se kam|tak|के अंदर|से कम|तक)`, "gi"),
];

/** The most recent price limit the user typed for the order ("under 300", "300 ke andar"), or null. */
export function statedLimit(userTexts: string[]): number | null {
  for (const text of [...userTexts].reverse()) {
    if (/\b(each|per (person|dish|plate|head))\b/i.test(text)) continue;
    const found = LIMITS.flatMap((re) => [...text.matchAll(re)])
      .map((m) => Number(m[1].replaceAll(",", ""))).filter((n) => n >= 20);
    if (found.length) return found[found.length - 1];
  }
  return null;
}

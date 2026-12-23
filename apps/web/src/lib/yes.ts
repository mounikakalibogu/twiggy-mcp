/**
 * Is this message a plain go-ahead to place an order? English, Hinglish and Hindi.
 *
 * Every word must be one we know, so anything extra ("haan lekin kam spicy", "yes, add a lassi")
 * is not a yes. Getting it wrong that way only costs one more question; the other way places an order.
 */
const words = (s: string) => new Set(s.split(" "));

const YES = words("yes yeah yep yup y ok okay sure confirm confirmed haan han haa ha haanji hanji bilkul theek thik sahi chalo हाँ हां जी ठीक बिल्कुल");
const ACTIONS = [
  /\b(go ahead|do it|order it|place (it|the order|my order|this order|order))\b/,
  /\b(kar|kr|mangwa|manga|bhej|laga) (do|dijiye|dena)\b/,
  /\b(kardo|krdo|mangwado|order karo|order kijiye)\b/,
  /(कर दो|कर दीजिए|ऑर्डर करो)/,
];
const FILLER = words(
  "please pls thanks thank you go ahead do it that this order place the my and is fine good great perfect i am " +
  "ji bhai yaar kar kr do dijiye dena karo kijiye kardo krdo mangwa manga mangwado bhej laga hai isko ise yeh ye order " +
  "है कर दो दीजिए करो ऑर्डर इसे प्लीज़ प्लीज",
);
const MAX_WORDS = 8;

export function isExplicitYes(text: string): boolean {
  if (text.includes("?")) return false;
  const clean = text.normalize("NFC").toLowerCase().replace(/(\d),(?=\d)/g, "$1");
  const tokens = clean.match(/[\p{L}\p{M}\p{N}]+/gu) ?? [];
  if (tokens.length === 0 || tokens.length > MAX_WORDS) return false;
  // Repeating the amount is fine ("yes 2860 is fine"); a small number is a quantity.
  if (!tokens.every((t) => YES.has(t) || FILLER.has(t) || /^\d{3,}$/.test(t))) return false;
  const phrase = tokens.join(" ");
  // "do" is also Hindi for two: "haan do kar do" asks for two, it does not confirm.
  if (/\bdo (kar|kr|bhej|mangwa|manga)\b/.test(phrase)) return false;
  return tokens.some((t) => YES.has(t)) || ACTIONS.some((a) => a.test(phrase));
}

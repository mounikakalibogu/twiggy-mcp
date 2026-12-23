import { isExplicitYes } from "./yes";

export type Language = "english" | "hinglish" | "hindi";

/** Everyday Hindi words in Latin letters that are neither English words nor dish names. */
const HINGLISH =
  /\b(kuch|kuchh|chahiye|chahie|khana|khila|khilao|mangwa|mangwao|mangao|karo|kar|haan|nahi|nahin|hai|hain|ke|ka|ki|liye|andar|bhej|bhejo|logon|bina|wala|wali|aur|ek|thoda|zyada|kam|accha|achha|mujhe|mera|meri|bhai|yaar|teekha|tikha|meetha|jaldi|dikhao|batao|kya|kaunsa|wahi)\b/i;

/** The language to reply in, from the user's latest message that says more than "yes". */
export function replyLanguage(userTexts: string[]): Language {
  const text = userTexts.findLast((t) => !isExplicitYes(t)) ?? userTexts.at(-1) ?? "";
  if (/[\u0900-\u097F]/.test(text)) return "hindi";
  return HINGLISH.test(text) ? "hinglish" : "english";
}

export const STYLE: Record<Language, { rule: string; ask: string }> = {
  english: { rule: "Reply in English only, even when dish names are Indian.", ask: "Shall I place this order?" },
  hinglish: { rule: "Reply in Hinglish: Hindi in Latin letters, the way the user writes. Every sentence, including questions, summaries and order updates.", ask: "Kya main yeh order place kar doon?" },
  hindi: { rule: "Reply in Hindi in Devanagari script. Every sentence, including questions, summaries and order updates.", ask: "क्या मैं यह ऑर्डर प्लेस कर दूँ?" },
};

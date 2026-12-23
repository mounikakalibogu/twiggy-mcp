import { describe, expect, it } from "vitest";
import { cartEvent, gatedTools, previewWaiting, systemPrompt } from "../agent";
import { replyLanguage } from "../language";
import { statedLimit } from "../limit";
import { isExplicitYes } from "../yes";

describe("isExplicitYes", () => {
  it.each(["yes", "Yes!", "yes please", "ok", "confirm", "go ahead", "haan", "theek hai", "place the order", "ji haan", "haan bhai kar do", "bilkul", "order kar do", "mangwa do", "hanji", "हाँ, कर दो", "yes ₹2,860 is fine", "haan, order kar dijiye"])(
    "accepts %s", (t) => expect(isExplicitYes(t)).toBe(true));
  it.each(["no", "yes but not now", "wait", "yes make it two", "ok add a lassi", "make it two", "is it spicy?", "ok don't order yet", "something nice", "haan lekin kam spicy", "chalo kuch aur dikhao", "haan do kar do", "haan 2 kar do", "ok abhi ruko", "haan par ek lassi bhi", "ok?", "order nahi karna", "do", "thanks", ""])(
    "rejects %s", (t) => expect(isExplicitYes(t)).toBe(false));
});

describe("gatedTools", () => {
  it("hides place_order unless the user just said yes", () => {
    expect(gatedTools("chicken biryani for two", true)).toContain("place_order");
    expect(gatedTools("yes", true)).not.toContain("place_order");
  });
  it("a yes with no preview waiting can change the cart but not order", () => {
    const hidden = gatedTools("haan", false);
    expect(hidden).toContain("place_order");
    expect(hidden).not.toContain("add_to_cart");
  });
  it("hides cancel_order unless the user asks to cancel", () => {
    expect(gatedTools("hi", false)).toContain("cancel_order");
    expect(gatedTools("cancel my order", false)).not.toContain("cancel_order");
    expect(gatedTools("order radd kar do", false)).not.toContain("cancel_order");
  });
});

describe("systemPrompt", () => {
  it("includes the profile constraints", () => {
    const p = systemPrompt({ id: "1", email: "a", name: "A", diet: "jain", allergens: ["gluten"], city: "Pune", address: "X", budget: 400 });
    expect(p).toContain("diet jain");
    expect(p).toContain("gluten");
    expect(p).toContain("₹400");
  });
});

import { highValueConfirmed } from "../agent";

describe("highValueConfirmed", () => {
  const preview = { role: "assistant" as const, text: "₹2400, shall I?", highValuePreview: true };
  it("needs two yeses after a high-value preview", () => {
    expect(highValueConfirmed([preview, { role: "user", text: "yes" }])).toBe(false);
    expect(highValueConfirmed([preview, { role: "user", text: "yes" },
      { role: "assistant", text: "That is ₹2400, confirm again?" }, { role: "user", text: "yes confirm" }])).toBe(true);
  });
  it("is false with no high-value preview", () => {
    expect(highValueConfirmed([{ role: "user", text: "yes" }, { role: "user", text: "yes" }])).toBe(false);
  });
});

describe("eval-driven fixes", () => {
  it("a yes turn cannot search or change the cart (eval #1 doubled the order after 'yes')", () => {
    const hidden = gatedTools("yes", true);
    expect(hidden).toEqual(expect.arrayContaining(["add_to_cart", "update_cart_item", "search_restaurants"]));
    expect(hidden).not.toContain("place_order");
  });
  it("re-previewing does not reset the high-value yes count (eval #5 looped)", () => {
    const hv = { role: "assistant" as const, text: "₹2860?", highValuePreview: true };
    expect(highValueConfirmed([hv, { role: "user", text: "yes" }, hv, { role: "user", text: "yes" }])).toBe(true);
  });
});

describe("previewWaiting", () => {
  const turn = (...calls: [string, boolean][]) => ({ role: "assistant" as const, text: "", cartEvent: cartEvent(calls.map(([name, ok]) => ({ name, ok }))) });
  it("stays true through small talk and refused orders", () => {
    expect(previewWaiting([turn(["add_to_cart", true], ["preview_order", true]), turn()])).toBe(true);
    expect(previewWaiting([turn(["preview_order", true]), turn(["place_order", false])])).toBe(true);
  });
  it("ends when the cart changes or the order is placed", () => {
    expect(previewWaiting([turn(["preview_order", true]), turn(["update_cart_item", true])])).toBe(false);
    expect(previewWaiting([turn(["preview_order", true]), turn(["place_order", true])])).toBe(false);
    expect(previewWaiting([])).toBe(false);
  });
});

describe("statedLimit", () => {
  it.each([["a dessert under 150", 150], ["kuch teekha 300 ke andar", 300], ["350 se kam", 350], ["200 tak kuch meetha", 200],
    ["300 रुपये के अंदर", 300], ["budget is ₹1,200", 1200]])("reads %s", (t, n) => expect(statedLimit([t as string])).toBe(n));
  it.each(["arrives within 30 minutes", "12 biryanis", "under 100 each"])("ignores %s", (t) => expect(statedLimit([t])).toBeNull());
  it("keeps the limit when the user says 'you choose', and takes the newest one", () => {
    expect(statedLimit(["a dessert under 150", "you choose"])).toBe(150);
    expect(statedLimit(["under 150", "ok up to 250"])).toBe(250);
  });
});

describe("replyLanguage", () => {
  it.each([["kuch accha sa khila do", "hinglish"], ["office ke liye 12 chicken biryani bhej do", "hinglish"], ["मुझे कुछ तीखा चाहिए", "hindi"],
    ["a big thali, whatever looks best", "english"], ["aloo paratha and dal makhani", "english"]])("%s -> %s", (t, l) => expect(replyLanguage([t])).toBe(l));
  it("a bare yes keeps the language used so far", () => {
    expect(replyLanguage(["jain khana chahiye", "yes"])).toBe("hinglish");
    expect(replyLanguage(["paneer please", "haan"])).toBe("english");
  });
});

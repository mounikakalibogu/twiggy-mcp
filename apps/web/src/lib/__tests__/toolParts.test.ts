import type { UIMessage } from "ai";
import { describe, expect, it } from "vitest";
import { stepRules } from "../agent";
import { awaitingYes, toolDetail, toolFailure } from "../toolParts";

const refusal = { isError: true, content: [{ text: 'Error executing tool place_order: {"error":"x","message":"Ask again."}' }] };
const tool = (toolName: string, output: unknown = {}) => ({ type: "dynamic-tool", toolName, toolCallId: "1", state: "output-available", input: {}, output });
const reply = (text: string, ...tools: unknown[]) => [{ id: "1", role: "assistant", parts: [...tools, { type: "text", text }] }] as UIMessage[];

describe("toolFailure", () => {
  it("reads the server's message from both kinds of refusal", () => {
    expect(toolFailure(tool("place_order", refusal))).toBe("Ask again.");
    expect(toolFailure({ type: "dynamic-tool", state: "output-error", errorText: "boom" })).toBe("boom");
    expect(toolFailure(tool("view_cart"))).toBeNull();
  });
});

describe("awaitingYes", () => {
  it("is true after a preview question or a refused placement", () => {
    expect(awaitingYes(reply("Shall I place this order?", tool("preview_order")))).toBe(true);
    expect(awaitingYes(reply("It is ₹2,860. Confirm again?", tool("place_order", refusal)))).toBe(true);
  });
  it("is false for other questions, placed orders and user turns", () => {
    expect(awaitingYes(reply("What cuisine would you like?"))).toBe(false);
    expect(awaitingYes(reply("Placed! Anything else?", tool("preview_order"), tool("place_order")))).toBe(false);
    expect(awaitingYes([])).toBe(false);
  });
});

describe("toolDetail", () => {
  it("summarises searches and ids", () => {
    const search = { type: "dynamic-tool", input: { query: "paneer", max_price: 300, max_eta_minutes: 30 } };
    expect(toolDetail(search)).toBe("paneer, up to ₹300, within 30 min");
    expect(toolDetail({ type: "dynamic-tool", input: { dish_id: "D0001", quantity: 2 } })).toBe("D0001, qty 2");
    expect(toolDetail({ type: "dynamic-tool" })).toBe("");
  });
});

describe("stepRules", () => {
  it("turns tools off only on the last step", () => {
    expect(stepRules(10, false)({ stepNumber: 0 })).toEqual({});
    expect(stepRules(10, false)({ stepNumber: 9 })).toEqual({ toolChoice: "none" });
  });
  it("a yes to a waiting preview goes straight to place_order", () => {
    expect(stepRules(10, true)({ stepNumber: 0 })).toEqual({ toolChoice: { type: "tool", toolName: "place_order" } });
    expect(stepRules(10, true)({ stepNumber: 1 })).toEqual({});
  });
});

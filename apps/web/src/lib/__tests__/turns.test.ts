import type { UIMessage } from "ai";
import { describe, expect, it } from "vitest";
import { previewWaiting, shownConfirmation } from "../agent";
import { summarizeUIMessages } from "../turns";

const tool = (toolName: string, output: unknown) => ({ type: "dynamic-tool", toolName, toolCallId: toolName, state: "output-available", input: {}, output });
const reply = (...parts: unknown[]) => ({ id: "a", role: "assistant", parts }) as UIMessage;

describe("summarizeUIMessages", () => {
  it("remembers the last preview shown, through a refused order", () => {
    const turns = summarizeUIMessages([
      reply(tool("preview_order", { structuredContent: { confirmation_id: "one" } })),
      reply(tool("preview_order", { structuredContent: { confirmation_id: "two" } })),
      reply(tool("place_order", { isError: true, content: [{ text: "ask again" }] })),
    ]);
    expect(shownConfirmation(turns)).toBe("two");
    expect(previewWaiting(turns)).toBe(true);
  });
  it("has nothing waiting once the order is placed", () => {
    const turns = summarizeUIMessages([
      reply(tool("preview_order", { structuredContent: { confirmation_id: "one" } }), tool("place_order", { structuredContent: { order_id: "o" } })),
    ]);
    expect(previewWaiting(turns)).toBe(false);
  });
});

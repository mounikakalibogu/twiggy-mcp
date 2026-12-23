import type { UIMessage } from "ai";
import { cartEvent, type TurnSummary } from "./agent";
import { toolFailure } from "./toolParts";

type ToolPartLike = { type: string; toolName?: string; state?: string; output?: unknown };

/** Reduce UI messages to the per-turn facts the code-level rules need. */
export function summarizeUIMessages(messages: UIMessage[]): TurnSummary[] {
  return messages.map((m) => {
    const parts = m.parts as ToolPartLike[];
    const text = parts.map((p) => (p.type === "text" ? (p as unknown as { text: string }).text : "")).join(" ").trim();
    const highValuePreview = parts.some((p) => p.type === "dynamic-tool" && p.toolName === "preview_order" &&
      p.state === "output-available" && isHighValue(p.output));
    const calls = parts.filter((p) => p.type === "dynamic-tool" && p.state?.startsWith("output-"))
      .map((p) => ({ name: p.toolName ?? "", ok: toolFailure(p) === null }));
    const confirmationId = parts.filter((p) => p.type === "dynamic-tool" && p.toolName === "preview_order")
      .map((p) => confirmationOf(p.output)).findLast(Boolean);
    return { role: m.role === "user" ? "user" : "assistant", text, highValuePreview, cartEvent: cartEvent(calls), confirmationId };
  });
}

export function isHighValue(output: unknown): boolean {
  const o = output as { structuredContent?: { requires_high_value_confirmation?: boolean }; requires_high_value_confirmation?: boolean };
  return Boolean(o?.structuredContent?.requires_high_value_confirmation ?? o?.requires_high_value_confirmation);
}

export function confirmationOf(output: unknown): string | undefined {
  const o = output as { structuredContent?: { confirmation_id?: string }; confirmation_id?: string } | undefined;
  return o?.structuredContent?.confirmation_id ?? o?.confirmation_id;
}

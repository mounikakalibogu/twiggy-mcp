import type { UIMessage } from "ai";

type ToolPart = { input?: unknown; type: string; toolName?: string; state?: string; output?: unknown; errorText?: string };

/** Why a tool call was refused, or null. MCP reports refusals either as an error or as output with isError. */
export function toolFailure(part: ToolPart): string | null {
  const output = part.output as { isError?: boolean; content?: { text?: string }[] } | undefined;
  const refused = part.state === "output-available" && output?.isError === true;
  if (part.state !== "output-error" && !refused) return null;
  const raw = (refused ? output?.content?.[0]?.text : part.errorText) ?? "Something went wrong.";
  try {
    return (JSON.parse(raw.replace(/^[^{]*/, "")) as { message?: string }).message ?? raw;
  } catch {
    return raw;
  }
}

/** True when Genie's last reply previewed an order (or was refused placing one) and is asking for a yes. */
export function awaitingYes(messages: UIMessage[]): boolean {
  const last = messages.at(-1);
  if (last?.role !== "assistant") return false;
  const tools = (last.parts as ToolPart[]).filter((p) => p.type === "dynamic-tool");
  const placed = tools.some((p) => p.toolName === "place_order" && p.state === "output-available" && toolFailure(p) === null);
  const asked = tools.some((p) => (p.toolName === "preview_order" && p.state === "output-available" && toolFailure(p) === null)
    || (p.toolName === "place_order" && toolFailure(p) !== null));
  const text = last.parts.map((p) => (p.type === "text" ? p.text : "")).join(" ");
  return asked && !placed && text.includes("?");
}

/** What a call was for, in a few words: "paneer, up to ₹300" for a search, the restaurant or dish id otherwise. */
export function toolDetail(part: ToolPart): string {
  const input = (part.input ?? {}) as Record<string, string | number | undefined>;
  const id = input.restaurant_id ?? input.dish_id ?? input.order_id;
  if (id) return input.quantity === undefined ? String(id) : `${id}, qty ${input.quantity}`;
  return [
    input.query, input.cuisine,
    input.max_price !== undefined && `up to ₹${input.max_price}`,
    input.max_eta_minutes !== undefined && `within ${input.max_eta_minutes} min`,
  ].filter(Boolean).join(", ");
}

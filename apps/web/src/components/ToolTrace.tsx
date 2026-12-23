"use client";

import type { DynamicToolUIPart } from "ai";
import { Check, ChevronDown, LoaderCircle, TriangleAlert } from "lucide-react";
import { toolDetail, toolFailure } from "@/lib/toolParts";

const LABELS: Record<string, [doing: string, done: string]> = {
  search_restaurants: ["Searching restaurants", "Searched restaurants"],
  get_menu: ["Reading the menu", "Read the menu"],
  add_to_cart: ["Adding to cart", "Added to cart"],
  update_cart_item: ["Updating the cart", "Updated the cart"],
  view_cart: ["Checking the cart", "Checked the cart"],
  preview_order: ["Preparing the preview", "Prepared the preview"],
  place_order: ["Placing the order", "Placed the order"],
  track_order: ["Checking the order", "Checked the order"],
  cancel_order: ["Cancelling the order", "Cancelled the order"],
  get_order_history: ["Looking up past orders", "Looked up past orders"],
};

/** A readable, collapsible trace of one MCP tool call. */
export default function ToolTrace({ part }: { part: DynamicToolUIPart }) {
  const failure = toolFailure(part);
  const detail = toolDetail(part);
  const done = part.state === "output-available" && failure === null;
  const [doing, finished] = LABELS[part.toolName] ?? [part.toolName, part.toolName];
  const Icon = failure !== null ? TriangleAlert : done ? Check : LoaderCircle;
  const tone = failure !== null ? "text-danger" : done ? "text-ok" : "animate-spin text-muted";
  return (
    <details className={`group rounded-lg text-sm ${failure !== null ? "bg-danger-soft" : "bg-panel"}`}>
      <summary className="flex min-h-11 list-none items-center gap-2 rounded-lg px-3 py-1.5 md:min-h-9 [&::-webkit-details-marker]:hidden">
        <Icon className={`size-4 shrink-0 ${tone}`} aria-hidden="true" />
        <span className="min-w-0 flex-1">
          {done ? finished : doing}
          {detail && <span className="text-muted"> · {detail}</span>}
          {failure !== null && <span className="block text-danger">{part.toolName === "place_order" ? "Not placed yet. Genie will check with you again." : failure}</span>}
        </span>
        <code className="hidden text-xs text-muted sm:inline">{part.toolName}</code>
        <ChevronDown className="size-4 shrink-0 text-muted transition-transform group-open:rotate-180" aria-hidden="true" />
      </summary>
      <div className="space-y-2 px-3 pb-3 font-mono text-xs text-muted">
        {failure !== null && <p className="whitespace-pre-wrap">Server said: {failure}</p>}
        <pre className="overflow-x-auto whitespace-pre-wrap">Input: {JSON.stringify(part.input)}</pre>
        {part.state === "output-available" && (
          <pre className="max-h-48 overflow-auto whitespace-pre-wrap" tabIndex={0}>Output: {JSON.stringify(part.output, null, 1).slice(0, 2000)}</pre>
        )}
      </div>
    </details>
  );
}

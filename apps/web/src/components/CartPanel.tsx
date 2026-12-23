"use client";

import { Bike, ChefHat, CircleCheck, ClipboardCheck, Clock, Flame, House, ShoppingBag, X } from "lucide-react";

export type CartLine = { dish_id: string; name: string; quantity: number; unit_price: number; line_total: number; spice_level: number; veg_type: string };
export type Cart = { restaurant_id: string | null; restaurant_name: string | null; items: CartLine[]; total: number; eta_minutes: number | null; budget: number; over_budget: boolean };
export type Order = { order_id: string; status: string; restaurant_name: string; total: number; expected_delivery_at: string; items: CartLine[] };

const STEPS = [
  ["PLACED", "Order placed", ClipboardCheck],
  ["ACCEPTED", "Accepted by the restaurant", CircleCheck],
  ["PREPARING", "Being prepared", ChefHat],
  ["OUT_FOR_DELIVERY", "Out for delivery", Bike],
  ["DELIVERED", "Delivered", House],
] as const;
const MARK: Record<string, [label: string, tone: string]> = {
  veg: ["Vegetarian", "border-[#15803d] text-[#15803d] dark:border-[#4ade80] dark:text-[#4ade80]"],
  egg: ["Contains egg", "border-[#a16207] text-[#a16207] dark:border-[#facc15] dark:text-[#facc15]"],
  nonveg: ["Non-vegetarian", "border-[#b91c1c] text-[#b91c1c] dark:border-[#f87171] dark:text-[#f87171]"],
};
const rupees = (n: number) => `₹${n.toLocaleString("en-IN")}`;

/** The square-and-dot mark used on Indian food packaging. */
function FoodMark({ type }: { type: string }) {
  const [label, tone] = MARK[type] ?? MARK.nonveg;
  return (
    <span role="img" aria-label={label} title={label} className={`mt-1 grid size-3.5 shrink-0 place-items-center rounded-[2px] border-[1.5px] ${tone}`}>
      <span className="size-1.5 rounded-full bg-current" />
    </span>
  );
}

function CartTicket({ cart, busy, onSay }: { cart: Cart; busy: boolean; onSay: (t: string) => void }) {
  return (
    <div className="ticket rounded-t-lg bg-raised p-4">
      <p className="font-semibold">{cart.restaurant_name}</p>
      <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
        <Clock className="size-4" aria-hidden="true" /> About {cart.eta_minutes} min
      </p>
      <ul className="my-4 space-y-3 border-y border-dashed border-line py-4">
        {cart.items.map((l) => (
          <li key={l.dish_id} className="flex gap-2">
            <FoodMark type={l.veg_type} />
            <div className="min-w-0 flex-1">
              <p className="leading-snug">{l.name}</p>
              <p className="mt-0.5 flex items-center gap-2 text-sm text-muted">
                <span>Qty {l.quantity}</span>
                <span className="inline-flex items-center gap-1">
                  <Flame className="size-3.5" aria-hidden="true" />{l.spice_level > 0 ? `Spice ${l.spice_level}/5` : "Not spicy"}
                </span>
              </p>
            </div>
            <span className="tabular-nums">{rupees(l.line_total)}</span>
          </li>
        ))}
      </ul>
      <p className="flex items-baseline justify-between text-lg font-bold">
        <span>Total</span><span className="tabular-nums">{rupees(cart.total)}</span>
      </p>
      {cart.over_budget && <p className="mt-1 text-sm text-danger">{rupees(cart.total - cart.budget)} over your {rupees(cart.budget)} budget</p>}
      <button disabled={busy} onClick={() => onSay("Show me the order preview")}
        className="mt-4 min-h-11 w-full rounded-lg border-2 border-ink font-semibold transition-colors hover:bg-panel disabled:opacity-50">
        Review order
      </button>
    </div>
  );
}

function OrderCard({ order }: { order: Order }) {
  const idx = STEPS.findIndex(([s]) => s === order.status);
  return (
    <li className="rounded-lg bg-raised p-4">
      <div className="flex justify-between gap-2 font-semibold">
        <span>{order.restaurant_name}</span><span className="tabular-nums">{rupees(order.total)}</span>
      </div>
      <p className="mt-0.5 text-sm text-muted">{order.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}</p>
      <p role="status" className="mt-3 font-semibold text-brand-text">{STEPS[idx]?.[1] ?? order.status}</p>
      <ol className="mt-2 flex items-center" aria-hidden="true">
        {STEPS.map(([s, , Icon], i) => (
          <li key={s} className={`flex items-center ${i > 0 ? "flex-1" : ""}`}>
            {i > 0 && <span className={`h-0.5 flex-1 transition-colors duration-300 ${i <= idx ? "bg-brand" : "bg-line"}`} />}
            <span className={`grid size-8 place-items-center rounded-full transition-colors duration-300 ${i <= idx ? "bg-brand text-on-brand" : "bg-panel text-muted"}`}>
              <Icon className="size-4" />
            </span>
          </li>
        ))}
      </ol>
    </li>
  );
}

type Props = { cart: Cart | null; orders: Order[]; busy: boolean; open: boolean; onClose: () => void; onSay: (t: string) => void };

/** Side panel on desktop; opened from the header as a full-screen view on phones. */
export default function CartPanel({ cart, orders, busy, open, onClose, onSay }: Props) {
  const live = orders.filter((o) => o.status !== "CANCELLED").slice(0, 2);
  return (
    <aside aria-label="Cart and orders" onKeyDown={(e) => { if (e.key === "Escape") onClose(); }}
      className={`${open ? "fixed inset-0 z-20 block" : "hidden"} overflow-y-auto bg-panel p-4 md:static md:block md:w-80 md:shrink-0 lg:w-96 lg:p-6`}>
      <div className="mb-3 flex min-h-11 items-center justify-between">
        <h2 className="text-xl font-bold">Your cart</h2>
        <button autoFocus={open} onClick={onClose} aria-label="Close cart" className="grid size-11 place-items-center rounded-lg md:hidden">
          <X className="size-5" aria-hidden="true" />
        </button>
      </div>
      {cart && cart.items.length > 0 ? <CartTicket cart={cart} busy={busy} onSay={onSay} /> : (
        <div className="rounded-lg border-2 border-dashed border-line p-6 text-center text-muted">
          <ShoppingBag className="mx-auto mb-2 size-6" aria-hidden="true" />
          <p>Nothing here yet. Tell Genie what you feel like eating.</p>
        </div>
      )}
      {live.length > 0 && (
        <>
          <h2 className="mb-3 mt-8 text-xl font-bold">Your orders</h2>
          <ul className="space-y-3">{live.map((o) => <OrderCard key={o.order_id} order={o} />)}</ul>
        </>
      )}
    </aside>
  );
}

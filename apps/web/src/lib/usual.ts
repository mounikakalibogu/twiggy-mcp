/** Preference memory (G2): derive "your usual" from the user's past orders. */
export type PastOrder = {
  status: string;
  restaurant_id: string;
  restaurant_name: string;
  items: { dish_id: string; name: string; quantity: number }[];
};

export type Usual = { dishId: string; name: string; restaurantId: string; restaurantName: string; quantity: number; times: number };

/** The dish ordered in the most (non-cancelled) orders; ties go to the most recent. Orders are newest first. */
export function findUsual(orders: PastOrder[]): Usual | null {
  const tally = new Map<string, Usual>();
  for (const o of orders) {
    if (o.status === "CANCELLED") continue;
    for (const i of o.items) {
      const seen = tally.get(i.dish_id);
      tally.set(i.dish_id, seen
        ? { ...seen, times: seen.times + 1 }
        : { dishId: i.dish_id, name: i.name, restaurantId: o.restaurant_id, restaurantName: o.restaurant_name, quantity: i.quantity, times: 1 });
    }
  }
  let best: Usual | null = null;
  for (const u of tally.values()) if (!best || u.times > best.times) best = u; // Map keeps first-seen (newest) order
  return best;
}

export function usualPromptLine(usual: Usual | null): string {
  if (!usual) return "Preference memory: no past orders yet. If the user asks for their usual, say so and ask what they'd like.";
  return `Preference memory: the user's usual is ${usual.quantity} x ${usual.name} (${usual.dishId}) from ${usual.restaurantName} (${usual.restaurantId}), ordered ${usual.times} time(s). For "my usual" / "same as last time" / "wahi purana", add exactly that with add_to_cart (the server re-checks it is still safe and open), then preview as always.`;
}

import { describe, expect, it } from "vitest";
import { findUsual, usualPromptLine, type PastOrder } from "../usual";

const order = (status: string, ...dishes: [string, string][]): PastOrder => ({
  status, restaurant_id: "R085", restaurant_name: "Sweet Corner 85",
  items: dishes.map(([dish_id, name]) => ({ dish_id, name, quantity: 1 })),
});

describe("findUsual", () => {
  it("picks the most frequently ordered dish", () => {
    const u = findUsual([order("DELIVERED", ["D1", "Dosa"]), order("DELIVERED", ["D2", "Idli"]), order("DELIVERED", ["D2", "Idli"])]);
    expect(u?.dishId).toBe("D2");
    expect(u?.times).toBe(2);
  });
  it("breaks ties with the most recent order and ignores cancelled ones", () => {
    expect(findUsual([order("DELIVERED", ["D1", "Dosa"]), order("DELIVERED", ["D2", "Idli"])])?.dishId).toBe("D1");
    expect(findUsual([order("CANCELLED", ["D9", "Vada"])])).toBeNull();
  });
  it("tells the agent when there is no history", () => {
    expect(usualPromptLine(null)).toMatch(/no past orders/);
    expect(usualPromptLine(findUsual([order("PLACED", ["D1", "Dosa"])]))).toMatch(/D1/);
  });
});

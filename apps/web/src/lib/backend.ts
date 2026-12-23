import { cookies } from "next/headers";

export const API_URL = (process.env.TWIGGY_API_URL ?? "http://127.0.0.1:8765").replace(/\/$/, "");
export const TOKEN_COOKIE = "twiggy_token";

export async function getToken(): Promise<string | undefined> {
  return (await cookies()).get(TOKEN_COOKIE)?.value;
}

export async function backend(path: string, init: RequestInit = {}, token?: string): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("content-type", "application/json");
  if (token) headers.set("authorization", `Bearer ${token}`);
  return fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
}

export type Profile = {
  id: string;
  email: string;
  name: string;
  diet: "veg" | "jain" | "eggetarian" | "nonveg";
  allergens: string[];
  city: string;
  address: string;
  budget: number;
};

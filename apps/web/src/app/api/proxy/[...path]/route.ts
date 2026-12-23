import { backend, getToken } from "@/lib/backend";

/** Forwards browser calls to the Commerce API with the user's token from the httpOnly cookie. */
async function forward(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  const token = await getToken();
  if (!token) return Response.json({ error: "unauthorized" }, { status: 401 });
  const { path } = await ctx.params;
  const url = new URL(req.url);
  const body = req.method === "GET" ? undefined : await req.text();
  const res = await backend(`/api/${path.join("/")}${url.search}`, { method: req.method, body }, token);
  // Pass the body through as a stream so Server-Sent Events (live tracking) arrive as they happen.
  const type = res.headers.get("content-type") ?? "application/json";
  const headers: Record<string, string> = { "content-type": type };
  if (type.startsWith("text/event-stream")) Object.assign(headers, { "cache-control": "no-cache, no-transform", "x-accel-buffering": "no" });
  return new Response(res.body, { status: res.status, headers });
}

export { forward as GET, forward as POST, forward as PUT };

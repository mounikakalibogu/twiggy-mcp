import { convertToModelMessages, createUIMessageStreamResponse, streamText, toUIMessageStream, type UIMessage } from "ai";
import { API_URL, backend, getToken, type Profile } from "@/lib/backend";
import { genieTurn } from "@/lib/genie";
import { summarizeUIMessages } from "@/lib/turns";

export const maxDuration = 60;

export async function POST(req: Request) {
  const token = await getToken();
  if (!token) return Response.json({ error: "unauthorized" }, { status: 401 });
  const meRes = await backend("/api/me", {}, token).catch(() => null);
  if (!meRes?.ok) return Response.json({ error: "unauthorized" }, { status: 401 });
  const profile = (await meRes.json()) as Profile;

  const { messages }: { messages: UIMessage[] } = await req.json();
  const { close, ...turn } = await genieTurn(API_URL, token, profile, summarizeUIMessages(messages));
  const result = streamText({
    ...turn,
    messages: await convertToModelMessages(messages),
    onFinish: close,
    onError: close,
  });
  return createUIMessageStreamResponse({ stream: toUIMessageStream({ stream: result.stream }) });
}

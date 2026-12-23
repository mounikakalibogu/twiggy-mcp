import { Suspense } from "react";
import Genie from "@/components/Genie";
import Login from "@/components/Login";
import { backend, getToken, type Profile } from "@/lib/backend";

async function Session() {
  const token = await getToken();
  let profile: Profile | null = null;
  if (token) {
    const res = await backend("/api/me", {}, token).catch(() => null);
    if (res?.ok) profile = (await res.json()) as Profile;
  }
  return profile ? <Genie profile={profile} /> : <Login />;
}

export default function Home() {
  return (
    <Suspense fallback={<p role="status" className="grid min-h-dvh place-items-center text-muted">Loading Genie…</p>}>
      <Session />
    </Suspense>
  );
}

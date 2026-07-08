async function getApiStatus(): Promise<string> {
  // Appel direct au service backend côté serveur (réseau Docker interne).
  const base = process.env.BACKEND_URL ?? "http://backend:8020";
  try {
    const res = await fetch(`${base}/api/health`, { cache: "no-store" });
    const body = await res.json();
    return body.status === "ok" ? "API connectée" : "API en erreur";
  } catch {
    return "API injoignable";
  }
}

export default async function Home() {
  const apiStatus = await getApiStatus();

  return (
    <main className="mx-auto max-w-3xl px-6 py-24">
      <p className="font-mono text-xs uppercase tracking-widest text-neutral-500">
        Phase 0 — squelette
      </p>
      <h1 className="mt-3 font-serif text-4xl">ÉcartBE</h1>
      <p className="mt-4 max-w-prose text-neutral-700">
        Comparateur de fichiers Excel assisté par IA — écarts entre deux
        indices d&apos;un métré, anomalies, synthèse et export.
      </p>
      <p className="mt-8 border-t border-[var(--color-rule)] pt-4 font-mono text-sm">
        état backend : {apiStatus}
      </p>
    </main>
  );
}

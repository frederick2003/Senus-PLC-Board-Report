import { PageShell } from "@/components/ui/page-shell";
import { fetchApiReadiness } from "@/features/system-status/api/fetch-api-readiness";
import { ApiStatusBadge } from "@/features/system-status/components/api-status-badge";

// Readiness is live state: never prerender it at build time.
export const dynamic = "force-dynamic";

export default async function HomePage() {
  const readiness = await fetchApiReadiness();

  return (
    <PageShell>
      <h1 className="text-3xl font-semibold tracking-tight">Senus PLC Board Report</h1>
      <p className="text-neutral-600 dark:text-neutral-400">
        Financial performance for Management, the Board, Equity Investors and Credit Providers.
      </p>
      <ApiStatusBadge readiness={readiness} />
    </PageShell>
  );
}

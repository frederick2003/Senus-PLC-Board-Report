import { PageShell } from "@/components/ui/page-shell";

export default function HomeLoading() {
  return (
    <PageShell>
      <p
        role="status"
        aria-busy="true"
        className="h-7 w-36 animate-pulse rounded-full bg-neutral-200 dark:bg-neutral-800"
      >
        <span className="sr-only">Checking API…</span>
      </p>
    </PageShell>
  );
}

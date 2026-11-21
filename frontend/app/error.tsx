"use client";

import { PageShell } from "@/components/ui/page-shell";

type HomeErrorProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function HomeError({ reset }: HomeErrorProps) {
  function handleRetry() {
    reset();
  }

  return (
    <PageShell>
      <h1 className="text-2xl font-semibold tracking-tight">Something went wrong</h1>
      <p className="text-neutral-600 dark:text-neutral-400">
        The page could not be loaded. Please try again.
      </p>
      <button
        type="button"
        onClick={handleRetry}
        className="w-fit rounded-md bg-neutral-900 px-4 py-2 text-sm font-medium text-white hover:bg-neutral-700 focus-visible:outline-2 focus-visible:outline-offset-2 dark:bg-neutral-100 dark:text-neutral-900 dark:hover:bg-neutral-300"
      >
        Try again
      </button>
    </PageShell>
  );
}

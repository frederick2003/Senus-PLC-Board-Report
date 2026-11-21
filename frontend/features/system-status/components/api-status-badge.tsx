import { cva } from "class-variance-authority";

import type { ApiReadiness } from "@/features/system-status/types";

const READINESS_LABELS = {
  ready: "API: ready",
  unavailable: "API: unavailable",
} as const satisfies Record<ApiReadiness, string>;

const badgeVariants = cva(
  "inline-flex w-fit items-center gap-2 rounded-full border px-3 py-1 text-sm font-medium",
  {
    variants: {
      readiness: {
        ready:
          "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-200",
        unavailable:
          "border-red-300 bg-red-50 text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200",
      },
    },
  },
);

const dotVariants = cva("size-2 rounded-full", {
  variants: {
    readiness: {
      ready: "bg-emerald-500",
      unavailable: "bg-red-500",
    },
  },
});

type ApiStatusBadgeProps = {
  readiness: ApiReadiness;
};

export function ApiStatusBadge({ readiness }: ApiStatusBadgeProps) {
  return (
    <p role="status" className={badgeVariants({ readiness })}>
      <span aria-hidden="true" className={dotVariants({ readiness })} />
      {READINESS_LABELS[readiness]}
    </p>
  );
}

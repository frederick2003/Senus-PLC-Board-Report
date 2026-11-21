import type { ReactNode } from "react";

type PageShellProps = {
  children: ReactNode;
};

/** The centred single-column `<main>` shared by the landing page and its route states. */
export function PageShell({ children }: PageShellProps) {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center gap-4 p-8">
      {children}
    </main>
  );
}

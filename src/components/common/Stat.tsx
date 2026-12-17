import type { ReactNode } from "react";

/** A small labelled value, used in result summaries. */
export function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="bg-muted/50 min-w-0 rounded-xl border px-3.5 py-3">
      <dt className="text-muted-foreground text-xs">{label}</dt>
      <dd className="mt-1 truncate text-sm font-semibold">{children}</dd>
    </div>
  );
}

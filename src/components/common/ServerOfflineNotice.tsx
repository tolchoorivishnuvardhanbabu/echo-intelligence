import { RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useApiBase, useHealth } from "@/hooks/queries";

import { Notice } from "./Notice";

/** Shown on every screen that needs the server while GET /health fails. */
export function ServerOfflineNotice({ className }: { className?: string }) {
  const health = useHealth();
  const base = useApiBase();
  if (!health.isError) return null;
  return (
    <Notice
      tone="error"
      title="The speech server can't be reached"
      {...(className ? { className } : {})}
      action={
        <>
          <Button size="sm" variant="outline" onClick={() => void health.refetch()} disabled={health.isFetching}>
            <RefreshCw className={health.isFetching ? "animate-spin" : ""} />
            Try again
          </Button>
        </>
      }
    >
      The application connects automatically, but the speech server at{" "}
      <span className="font-mono break-all">{base}</span> is currently unavailable.
      Try again shortly. If this continues, the application owner needs to check the server connection.
    </Notice>
  );
}

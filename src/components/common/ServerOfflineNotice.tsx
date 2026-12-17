import { Link } from "@tanstack/react-router";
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
          <Button size="sm" variant="ghost" asChild>
            <Link to="/settings">Change server address</Link>
          </Button>
        </>
      }
    >
      Nothing answers at <span className="font-mono break-all">{base}</span>. Start the server
      (in the <span className="font-mono">backend</span> folder:{" "}
      <span className="font-mono">uvicorn app.main:app --port 8000</span>) and try again.
    </Notice>
  );
}

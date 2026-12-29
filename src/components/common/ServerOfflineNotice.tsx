import { RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useApiBase, useHealth } from "@/hooks/queries";
import { ApiError, errorMessage } from "@/services/api";

import { Notice } from "./Notice";

/** Shown on every screen that needs the server while GET /health fails. */
export function ServerOfflineNotice({ className }: { className?: string }) {
  const health = useHealth();
  const base = useApiBase();
  if (!health.isError) return null;
  const configurationError = health.error instanceof ApiError && health.error.code === "API_CONFIGURATION_ERROR";
  return (
    <Notice
      tone="error"
      title={configurationError ? "Speech server configuration is missing or invalid" : "The speech server can't be reached"}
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
      {configurationError ? errorMessage(health.error) : (
        <>
          The application connects automatically, but the speech server at{" "}
          <span className="font-mono break-all">{base}</span> is currently unavailable.
          Try again shortly. If this continues, the application owner needs to check the server connection.
        </>
      )}
    </Notice>
  );
}

import { Link } from "@tanstack/react-router";

import { useHealth } from "@/hooks/queries";
import { ApiError } from "@/services/api";
import { cn } from "@/lib/utils";

/** Live state of the speech server, from GET /health. */
export function ServerStatus({ className }: { className?: string }) {
  const health = useHealth();
  const state = health.isPending
    ? { label: "Checking server", dot: "bg-muted-foreground animate-pulse" }
    : health.isError
      ? { label: health.error instanceof ApiError && health.error.code === "API_CONFIGURATION_ERROR" ? "Server not configured" : "Server offline", dot: "bg-destructive" }
      : health.data.ready
        ? { label: "Server online", dot: "bg-success" }
        : { label: "Server needs FFmpeg", dot: "bg-warning" };
  return (
    <Link
      to="/settings"
      className={cn(
        "bg-card text-muted-foreground hover:text-foreground inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors",
        className,
      )}
    >
      <span className={cn("size-2 rounded-full", state.dot)} />
      {state.label}
    </Link>
  );
}

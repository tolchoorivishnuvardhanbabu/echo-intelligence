import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { History as HistoryIcon } from "lucide-react";
import { toast } from "sonner";

import { Notice } from "@/components/common/Notice";
import { PageHeader } from "@/components/common/PageHeader";
import { ServerOfflineNotice } from "@/components/common/ServerOfflineNotice";
import { HistoryCard } from "@/components/history/HistoryCard";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useHealth, useHistory } from "@/hooks/queries";
import { errorMessage } from "@/services/api";
import { deleteHistoryItem } from "@/services/historyService";
import type { HistoryKind } from "@/types/api";

const PAGE_SIZE = 10;

export const Route = createFileRoute("/history")({
  validateSearch: (search: Record<string, unknown>): { kind?: HistoryKind; page?: number } => {
    const kind = search["kind"];
    const page = Number(search["page"]);
    return {
      ...(kind === "stt" || kind === "tts" ? { kind } : {}),
      ...(Number.isInteger(page) && page > 1 ? { page } : {}),
    };
  },
  head: () => ({
    meta: [
      { title: "History — Speech Intelligence" },
      { name: "description", content: "Past transcriptions and generated speech saved on your server." },
      { property: "og:title", content: "History — Speech Intelligence" },
      { property: "og:description", content: "Past transcriptions and generated speech saved on your server." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: HistoryPage,
});

function HistoryPage() {
  const search = Route.useSearch();
  const navigate = Route.useNavigate();
  const queryClient = useQueryClient();
  const health = useHealth();
  const page = search.page ?? 1;
  const history = useHistory(search.kind, PAGE_SIZE, (page - 1) * PAGE_SIZE);

  const remove = useMutation({
    mutationFn: deleteHistoryItem,
    onSuccess: () => {
      toast.success("Deleted");
      return queryClient.invalidateQueries({ queryKey: ["history"] });
    },
    onError: (error) => toast.error(errorMessage(error)),
  });

  function go(kind: HistoryKind | undefined, nextPage: number) {
    void navigate({
      to: ".",
      search: { ...(kind ? { kind } : {}), ...(nextPage > 1 ? { page: nextPage } : {}) },
    });
  }

  const total = history.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <>
      <PageHeader
        eyebrow="History"
        title="Past work"
        description="Every transcription and generated speech file saved on your server. Open one to read, copy, play or download it again."
      />
      <ServerOfflineNotice className="mb-6" />

      <Tabs
        value={search.kind ?? "all"}
        onValueChange={(next) => go(next === "stt" || next === "tts" ? next : undefined, 1)}
        className="mb-5"
      >
        <TabsList>
          <TabsTrigger value="all">All</TabsTrigger>
          <TabsTrigger value="stt">Transcriptions</TabsTrigger>
          <TabsTrigger value="tts">Speech</TabsTrigger>
        </TabsList>
      </Tabs>

      {health.isError ? null : history.isPending ? (
        <div className="space-y-3">
          {[0, 1, 2].map((row) => (
            <Skeleton key={row} className="h-[74px] w-full rounded-2xl" />
          ))}
        </div>
      ) : history.isError ? (
        <Notice
          tone="error"
          title="The history could not be loaded"
          action={
            <Button size="sm" variant="outline" onClick={() => void history.refetch()}>
              Try again
            </Button>
          }
        >
          {errorMessage(history.error)}
        </Notice>
      ) : history.data.items.length === 0 ? (
        <div className="text-muted-foreground bg-card flex flex-col items-center gap-3 rounded-2xl border border-dashed py-16 text-center">
          <HistoryIcon className="size-8 opacity-50" />
          <p className="max-w-xs text-sm">
            {page > 1
              ? "There is nothing on this page."
              : "Nothing here yet. Finished transcriptions and generated speech are saved automatically."}
          </p>
          {page > 1 ? (
            <Button size="sm" variant="outline" onClick={() => go(search.kind, 1)}>
              Back to the first page
            </Button>
          ) : null}
        </div>
      ) : (
        <>
          <ul className="space-y-3">
            {history.data.items.map((item) => (
              <HistoryCard
                key={item.id}
                item={item}
                deleting={remove.isPending && remove.variables === item.id}
                onDelete={() => remove.mutate(item.id)}
              />
            ))}
          </ul>
          <div className="mt-6 flex items-center justify-between gap-3">
            <p className="text-muted-foreground text-sm">
              {total} {total === 1 ? "entry" : "entries"} · page {page} of {pages}
            </p>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => go(search.kind, page - 1)}>
                Previous
              </Button>
              <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => go(search.kind, page + 1)}>
                Next
              </Button>
            </div>
          </div>
        </>
      )}
    </>
  );
}

import { format } from "date-fns";
import { AnimatePresence, motion } from "framer-motion";
import { AudioLines, ChevronDown, Download, Loader2, Trash2, Volume2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { AudioPlayer } from "@/components/common/AudioPlayer";
import { CopyButton } from "@/components/common/CopyButton";
import { TranscriptionResult } from "@/components/stt/TranscriptionResult";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { isRtlLanguage } from "@/config/languages";
import { formatDuration } from "@/lib/audio";
import { deliverFile } from "@/lib/download";
import { cn } from "@/lib/utils";
import { errorMessage } from "@/services/api";
import { fetchTtsAudio, ttsAudioUrl } from "@/services/ttsService";
import type { HistoryItem } from "@/types/api";

export function HistoryCard({
  item,
  onDelete,
  deleting,
}: {
  item: HistoryItem;
  onDelete: () => void;
  deleting: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const Icon = item.kind === "stt" ? AudioLines : Volume2;
  const title = item.kind === "stt" ? item.data.filename : item.data.text;
  const detail =
    item.kind === "stt"
      ? `${item.data.detected_source_language.name}${
          item.data.translated_transcription && item.data.target_language
            ? ` → ${item.data.target_language.name}`
            : ""
        } · ${formatDuration(item.data.audio_duration_seconds)}`
      : `${item.data.language.name} · ${formatDuration(item.data.audio_duration_seconds)} · ${item.data.audio_format.toUpperCase()}`;

  async function downloadAudio() {
    if (item.kind !== "tts") return;
    setDownloading(true);
    try {
      const blob = await fetchTtsAudio(item.data);
      await deliverFile(blob, `speech-${item.id.slice(0, 8)}.${item.data.audio_format}`);
    } catch (error) {
      toast.error(
        errorMessage(error) || "This audio is no longer on the server.",
      );
    } finally {
      setDownloading(false);
    }
  }

  return (
    <li className="bg-card shadow-soft rounded-2xl border">
      <div className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-3 p-4 sm:grid-cols-[auto_minmax(0,1fr)_auto]">
        <span className="bg-primary/10 text-primary flex size-10 items-center justify-center rounded-xl">
          <Icon className="size-[18px]" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{title}</p>
          <p className="text-muted-foreground truncate text-xs">
            {item.kind === "stt" ? "Transcription" : "Speech"} · {detail} ·{" "}
            {format(new Date(item.created_at), "d MMM yyyy, HH:mm")}
          </p>
        </div>
        <div className="col-span-2 flex shrink-0 items-center gap-1 sm:col-span-1">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
          >
            <ChevronDown className={cn("transition-transform", open && "rotate-180")} />
            {open ? "Hide" : "Open"}
          </Button>
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button type="button" variant="ghost" size="sm" disabled={deleting} className="text-destructive hover:text-destructive">
                {deleting ? <Loader2 className="animate-spin" /> : <Trash2 />}
                Delete
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Delete this entry?</AlertDialogTitle>
                <AlertDialogDescription>
                  {item.kind === "stt"
                    ? "The saved transcript is removed from the server. This can't be undone."
                    : "The saved text and its audio file are removed from the server. This can't be undone."}
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Keep it</AlertDialogCancel>
                <AlertDialogAction onClick={onDelete}>Delete</AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      </div>
      <AnimatePresence initial={false}>
        {open ? (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="border-t p-4">
              {item.kind === "stt" ? (
                <TranscriptionResult result={item.data} />
              ) : (
                <div className="flex flex-col gap-3">
                  <AudioPlayer
                    src={ttsAudioUrl(item.data)}
                    label="generated speech"
                    unavailableMessage="This audio is no longer on the server; generated files are kept for a limited time."
                  />
                  <p
                    lang={item.data.language.code}
                    dir={isRtlLanguage(item.data.language.code) ? "rtl" : "ltr"}
                    className="bg-muted/40 max-h-60 overflow-y-auto rounded-xl border p-4 text-[15px] leading-7 whitespace-pre-wrap"
                  >
                    {item.data.text}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <CopyButton text={item.data.text} label="Copy text" />
                    <Button type="button" variant="outline" size="sm" disabled={downloading} onClick={() => void downloadAudio()}>
                      {downloading ? <Loader2 className="animate-spin" /> : <Download />}
                      Download {item.data.audio_format.toUpperCase()}
                    </Button>
                  </div>
                </div>
              )}
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </li>
  );
}

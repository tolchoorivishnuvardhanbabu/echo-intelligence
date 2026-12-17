import { useQueryClient } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { AnimatePresence, motion } from "framer-motion";
import { AudioLines, Loader2, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { AudioPlayer } from "@/components/common/AudioPlayer";
import { LanguageSelect } from "@/components/common/LanguageSelect";
import { Notice } from "@/components/common/Notice";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel, PanelTitle } from "@/components/common/Panel";
import { ServerOfflineNotice } from "@/components/common/ServerOfflineNotice";
import { FileDropzone } from "@/components/stt/FileDropzone";
import { TranscriptionResult } from "@/components/stt/TranscriptionResult";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { transcriptionLanguages, translationTargets } from "@/config/languages";
import { useHealth, useSttLanguages } from "@/hooks/queries";
import { useElapsedSeconds } from "@/hooks/use-elapsed";
import { MAX_UPLOAD_MB, formatClock, validateAudioFile } from "@/lib/audio";
import { useSettings } from "@/lib/settings";
import { errorMessage, isAbortError } from "@/services/api";
import { transcribeAudio } from "@/services/sttService";
import type { TranscribeResponse } from "@/types/api";

export const Route = createFileRoute("/speech-to-text")({
  head: () => ({
    meta: [
      { title: "Speech to Text — Speech Intelligence" },
      {
        name: "description",
        content:
          "Upload audio, detect the spoken language automatically, and get a transcript you can translate, copy and download.",
      },
      { property: "og:title", content: "Speech to Text — Speech Intelligence" },
      {
        property: "og:description",
        content:
          "Upload audio, detect the spoken language automatically, and get a transcript you can translate, copy and download.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: SpeechToTextPage,
});

type Phase =
  | { name: "idle" }
  | { name: "uploading"; fraction: number }
  | { name: "processing" }
  | { name: "done"; result: TranscribeResponse }
  | { name: "error"; message: string };

function SpeechToTextPage() {
  const settings = useSettings();
  const health = useHealth();
  const languages = useSttLanguages();
  const queryClient = useQueryClient();

  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [target, setTarget] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const abortRef = useRef<AbortController | null>(null);

  const targets = useMemo(() => translationTargets(languages.data?.languages ?? []), [languages.data]);
  const spoken = useMemo(() => transcriptionLanguages(languages.data?.languages ?? []), [languages.data]);
  // The saved default applies only while the server still offers it.
  const chosenTarget = target ?? settings.defaultTargetLanguage;
  const targetCode = targets.some((language) => language.code === chosenTarget) ? chosenTarget : "";

  const maxUploadMb = health.data?.limits.max_upload_mb ?? MAX_UPLOAD_MB;
  const maxAudioMinutes = health.data?.limits.max_audio_minutes ?? null;
  const busy = phase.name === "uploading" || phase.name === "processing";
  const elapsed = useElapsedSeconds(busy);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => () => abortRef.current?.abort(), []);

  function selectFile(next: File) {
    const check = validateAudioFile(next, maxUploadMb);
    if (!check.ok) {
      setFileError(check.message);
      return;
    }
    setFileError(null);
    setFile(next);
    setPhase({ name: "idle" });
  }

  function clearFile() {
    setFile(null);
    setFileError(null);
    setPhase({ name: "idle" });
  }

  async function transcribe() {
    if (!file || busy) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setPhase({ name: "uploading", fraction: 0 });
    try {
      const result = await transcribeAudio(
        file,
        { targetLanguage: targetCode || null },
        {
          signal: controller.signal,
          onUploadProgress: (fraction) =>
            setPhase(fraction >= 1 ? { name: "processing" } : { name: "uploading", fraction }),
        },
      );
      setPhase({ name: "done", result });
      toast.success("Transcription finished");
      void queryClient.invalidateQueries({ queryKey: ["history"] });
    } catch (error) {
      if (isAbortError(error)) {
        setPhase({ name: "idle" });
        return;
      }
      setPhase({ name: "error", message: errorMessage(error) });
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Speech to Text"
        title="Turn audio into text"
        description="Upload a recording. The spoken language is detected automatically, and the transcript can be translated into the language you choose."
      />
      <ServerOfflineNotice className="mb-6" />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <Panel>
          <PanelTitle hint="Your file is sent to your own server and removed once it is processed.">
            Audio
          </PanelTitle>
          <FileDropzone
            file={file}
            onSelect={selectFile}
            onClear={clearFile}
            disabled={busy}
            maxUploadMb={maxUploadMb}
            maxAudioMinutes={maxAudioMinutes}
          />
          {fileError ? (
            <Notice tone="error" className="mt-3">
              {fileError}
            </Notice>
          ) : null}
          {previewUrl && file ? (
            <div className="mt-3">
              <AudioPlayer src={previewUrl} label={file.name} unavailableMessage="This browser can't preview this file, but it can still be transcribed." />
            </div>
          ) : null}

          <div className="mt-6 space-y-2">
            <Label htmlFor="stt-target">Output language</Label>
            <LanguageSelect
              id="stt-target"
              value={targetCode}
              onChange={setTarget}
              languages={targets}
              placeholder="Keep the spoken language"
              noneLabel="Keep the spoken language"
              disabled={busy || languages.isPending}
            />
            <p className="text-muted-foreground text-xs leading-relaxed">
              {languages.isError
                ? "The language list could not be loaded from the server."
                : languages.isPending
                  ? "Loading languages from the server…"
                  : targets.length === 0
                    ? "Translation is turned off on the server, so the transcript stays in the spoken language."
                    : `The server can transcribe ${spoken.length} languages and translate into ${targets.length}.`}
            </p>
          </div>

          <div className="mt-6 flex flex-wrap gap-2">
            <Button
              type="button"
              size="lg"
              className="bg-brand-gradient shadow-glow rounded-xl"
              disabled={!file || busy}
              onClick={() => void transcribe()}
            >
              {busy ? <Loader2 className="animate-spin" /> : <AudioLines />}
              {busy ? "Working…" : "Transcribe"}
            </Button>
            {busy ? (
              <Button type="button" size="lg" variant="outline" className="rounded-xl" onClick={() => abortRef.current?.abort()}>
                Cancel
              </Button>
            ) : null}
            {phase.name === "done" ? (
              <Button type="button" size="lg" variant="ghost" className="rounded-xl" onClick={clearFile}>
                <RotateCcw />
                New transcription
              </Button>
            ) : null}
          </div>
        </Panel>

        <Panel delay={0.08} className="min-h-80">
          <PanelTitle>Transcript</PanelTitle>
          <AnimatePresence mode="wait">
            {phase.name === "uploading" || phase.name === "processing" ? (
              <motion.div
                key="busy"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex flex-col gap-4 py-8"
                role="status"
              >
                <div className="flex items-end justify-center gap-1.5" aria-hidden>
                  {[0, 1, 2, 3, 4, 5, 6].map((bar) => (
                    <motion.span
                      key={bar}
                      className="bg-brand-gradient w-1.5 rounded-full"
                      animate={{ height: [10, 36, 14, 28, 10] }}
                      transition={{ duration: 1.2, repeat: Infinity, delay: bar * 0.1, ease: "easeInOut" }}
                    />
                  ))}
                </div>
                <p className="text-center font-medium">
                  {phase.name === "uploading"
                    ? `Uploading… ${Math.round(phase.fraction * 100)}%`
                    : "Detecting the language and transcribing…"}
                </p>
                {phase.name === "uploading" ? (
                  <Progress value={phase.fraction * 100} className="mx-auto max-w-sm" />
                ) : (
                  <p className="text-muted-foreground text-center text-sm">
                    {formatClock(elapsed)} elapsed. Long recordings, and the first run after the
                    server starts, take longer.
                  </p>
                )}
              </motion.div>
            ) : phase.name === "done" ? (
              <motion.div key="done" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
                <TranscriptionResult result={phase.result} />
              </motion.div>
            ) : phase.name === "error" ? (
              <motion.div key="error" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <Notice
                  tone="error"
                  title="The transcription failed"
                  action={
                    <Button size="sm" variant="outline" onClick={() => void transcribe()} disabled={!file}>
                      Try again
                    </Button>
                  }
                >
                  {phase.message}
                </Notice>
              </motion.div>
            ) : (
              <motion.div
                key="idle"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="text-muted-foreground flex flex-col items-center gap-3 py-14 text-center"
              >
                <AudioLines className="size-8 opacity-50" />
                <p className="max-w-xs text-sm">
                  The transcript appears here once you upload a recording and press Transcribe.
                </p>
              </motion.div>
            )}
          </AnimatePresence>
        </Panel>
      </div>
    </>
  );
}

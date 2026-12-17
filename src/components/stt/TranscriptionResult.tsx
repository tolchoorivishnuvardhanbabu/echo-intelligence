import { Download } from "lucide-react";
import { useState } from "react";

import { CopyButton } from "@/components/common/CopyButton";
import { Notice } from "@/components/common/Notice";
import { Stat } from "@/components/common/Stat";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { isRtlLanguage } from "@/config/languages";
import { formatClock, formatDuration } from "@/lib/audio";
import { deliverFile } from "@/lib/download";
import type { TranscribeResponse } from "@/types/api";

type View = "translated" | "original" | "segments";

/** Everything the server returned for one transcription. Used on Speech to Text and History. */
export function TranscriptionResult({ result }: { result: TranscribeResponse }) {
  const translated = result.translated_transcription;
  const [view, setView] = useState<View>(translated ? "translated" : "original");

  const showing = view === "translated" && translated ? translated : result.original_transcription;
  const showingCode =
    view === "translated" && translated && result.target_language
      ? result.target_language.code
      : result.detected_source_language.code;

  function download() {
    const variant = view === "translated" && translated ? "translated" : "original";
    const blob = new Blob([showing], { type: "text/plain;charset=utf-8" });
    void deliverFile(blob, `transcription-${result.id.slice(0, 8)}-${variant}.txt`);
  }

  return (
    <div className="flex flex-col gap-4">
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Spoken language">
          {result.detected_source_language.name} · {Math.round(result.language_probability * 100)}%
        </Stat>
        <Stat label="Output language">
          {translated && result.target_language
            ? result.target_language.name
            : result.detected_source_language.name}
        </Stat>
        <Stat label="Audio length">{formatDuration(result.audio_duration_seconds)}</Stat>
        <Stat label="Processing time">{formatDuration(result.processing_duration_seconds)}</Stat>
      </dl>

      {result.low_confidence ? (
        <Notice tone="warning" title="The spoken language is uncertain">
          The model was only {Math.round(result.language_probability * 100)}% sure this is{" "}
          {result.detected_source_language.name}, so the text may be less accurate.
        </Notice>
      ) : null}
      {result.translation_status === "unavailable" ? (
        <Notice tone="warning" title="The translation was not produced">
          {result.translation_message ?? "The server could not translate this transcript."} The
          text below is in the spoken language.
        </Notice>
      ) : null}
      {result.translation_status === "skipped_same_language" ? (
        <Notice tone="info">
          The recording is already in {result.detected_source_language.name}, so no translation
          was needed.
        </Notice>
      ) : null}

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs value={view} onValueChange={(next) => setView(next as View)}>
          <TabsList>
            {translated ? <TabsTrigger value="translated">Translation</TabsTrigger> : null}
            <TabsTrigger value="original">{translated ? "Original" : "Transcript"}</TabsTrigger>
            <TabsTrigger value="segments">Timestamps</TabsTrigger>
          </TabsList>
        </Tabs>
        <div className="flex gap-2">
          <CopyButton text={showing} />
          <Button type="button" variant="outline" size="sm" onClick={download}>
            <Download />
            Download .txt
          </Button>
        </div>
      </div>

      {view === "segments" ? (
        <ol className="bg-muted/40 max-h-96 space-y-2 overflow-y-auto rounded-xl border p-4">
          {result.segments.length === 0 ? (
            <li className="text-muted-foreground text-sm">The server returned no timestamps.</li>
          ) : (
            result.segments.map((segment, index) => (
              <li key={index} className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
                <span className="text-primary font-mono text-xs leading-6 tabular-nums">
                  {formatClock(segment.start)}–{formatClock(segment.end)}
                </span>
                <span
                  lang={result.detected_source_language.code}
                  dir={isRtlLanguage(result.detected_source_language.code) ? "rtl" : "ltr"}
                  className="leading-6"
                >
                  {segment.text}
                </span>
              </li>
            ))
          )}
        </ol>
      ) : (
        <p
          data-testid="transcript-text"
          lang={showingCode}
          dir={isRtlLanguage(showingCode) ? "rtl" : "ltr"}
          className="bg-muted/40 max-h-96 overflow-y-auto rounded-xl border p-4 text-[15px] leading-7 whitespace-pre-wrap"
        >
          {showing}
        </p>
      )}

      <p className="text-muted-foreground text-xs">
        Recognition model: <span className="font-mono">{result.stt_model}</span>
        {result.translation_model ? (
          <>
            {" "}
            · Translation model: <span className="font-mono">{result.translation_model}</span>
          </>
        ) : null}
      </p>
    </div>
  );
}

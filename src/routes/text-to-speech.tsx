import { useQueryClient } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { motion } from "framer-motion";
import { Download, Loader2, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { AudioPlayer } from "@/components/common/AudioPlayer";
import { LanguageSelect } from "@/components/common/LanguageSelect";
import { Notice } from "@/components/common/Notice";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel, PanelTitle } from "@/components/common/Panel";
import { ServerOfflineNotice } from "@/components/common/ServerOfflineNotice";
import { Stat } from "@/components/common/Stat";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { isRtlLanguage } from "@/config/languages";
import { useTtsLanguages } from "@/hooks/queries";
import { useElapsedSeconds } from "@/hooks/use-elapsed";
import { formatClock, formatDuration } from "@/lib/audio";
import { deliverFile } from "@/lib/download";
import { useSettings } from "@/lib/settings";
import { cn } from "@/lib/utils";
import { errorMessage, isAbortError } from "@/services/api";
import { fetchTtsAudio, generateSpeech, ttsAudioUrl } from "@/services/ttsService";
import type { AudioFormat, SpeechSpeed, TtsRequest, TtsResponse } from "@/types/api";

export const Route = createFileRoute("/text-to-speech")({
  head: () => ({
    meta: [
      { title: "Text to Speech — Speech Intelligence" },
      {
        name: "description",
        content:
          "Type or paste text, choose a language and voice, and generate natural speech you can play and download.",
      },
      { property: "og:title", content: "Text to Speech — Speech Intelligence" },
      {
        property: "og:description",
        content:
          "Type or paste text, choose a language and voice, and generate natural speech you can play and download.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: TextToSpeechPage,
});

const DEFAULT_VOICE = "__default__";
const SPEEDS: SpeechSpeed[] = ["slow", "normal", "fast"];

type Phase =
  | { name: "idle" }
  | { name: "generating" }
  | { name: "done"; result: TtsResponse }
  | { name: "error"; message: string };

function TextToSpeechPage() {
  const settings = useSettings();
  const languages = useTtsLanguages();
  const queryClient = useQueryClient();

  const [text, setText] = useState("");
  const [language, setLanguage] = useState<string | null>(null);
  const [voice, setVoice] = useState(DEFAULT_VOICE);
  const [speed, setSpeed] = useState<SpeechSpeed | null>(null);
  const [format, setFormat] = useState<AudioFormat | null>(null);
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const [downloading, setDownloading] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const available = languages.data?.languages ?? [];
  const formats = (languages.data?.formats ?? []).filter(
    (item): item is AudioFormat => item === "mp3" || item === "wav",
  );
  const maxCharacters = languages.data?.max_characters ?? 0;

  // Saved defaults apply only while the server still offers them.
  const chosenLanguage = language ?? settings.defaultTtsLanguage;
  const selected = available.find((item) => item.code === chosenLanguage) ?? null;
  const voices = selected?.voices ?? [];
  const chosenFormat = format ?? settings.ttsFormat;
  const activeFormat = formats.includes(chosenFormat) ? chosenFormat : (formats[0] ?? null);
  const activeSpeed = speed ?? settings.ttsSpeed;

  const characters = text.trim().length;
  const tooLong = maxCharacters > 0 && characters > maxCharacters;
  const busy = phase.name === "generating";
  const elapsed = useElapsedSeconds(busy);
  const canGenerate = characters > 0 && !tooLong && selected !== null && !busy;

  useEffect(() => () => abortRef.current?.abort(), []);

  async function generate() {
    if (!canGenerate || !selected) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setPhase({ name: "generating" });
    const request: TtsRequest = {
      text: text.trim(),
      language: selected.code,
      ...(activeFormat ? { format: activeFormat } : {}),
      voice: {
        speed: activeSpeed,
        ...(voice !== DEFAULT_VOICE && voices.some((item) => item.id === voice) ? { voice } : {}),
      },
    };
    try {
      const result = await generateSpeech(request, controller.signal);
      setPhase({ name: "done", result });
      toast.success("Speech generated");
      void queryClient.invalidateQueries({ queryKey: ["history"] });
    } catch (error) {
      if (isAbortError(error)) {
        setPhase({ name: "idle" });
        return;
      }
      setPhase({ name: "error", message: errorMessage(error) });
    }
  }

  async function download(result: TtsResponse) {
    setDownloading(true);
    try {
      const blob = await fetchTtsAudio(result);
      await deliverFile(blob, `speech-${result.id.slice(0, 8)}.${result.audio_format}`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setDownloading(false);
    }
  }

  return (
    <>
      <PageHeader
        eyebrow="Text to Speech"
        title="Turn text into speech"
        description="Type or paste text, pick a language the speech model supports, and generate audio you can play here and download."
      />
      <ServerOfflineNotice className="mb-6" />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
        <Panel>
          <PanelTitle>Text</PanelTitle>
          <Label htmlFor="tts-text" className="sr-only">
            Text to speak
          </Label>
          <Textarea
            id="tts-text"
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="Type or paste the text to speak…"
            lang={selected?.code}
            dir={isRtlLanguage(selected?.code) ? "rtl" : "ltr"}
            disabled={busy}
            className="min-h-56 resize-y rounded-xl text-[15px] leading-7"
          />
          <div className="mt-2 flex items-center justify-between gap-3 text-xs">
            <span className={cn("text-muted-foreground", tooLong && "text-destructive font-medium")}>
              {tooLong ? `Too long: the server accepts up to ${maxCharacters.toLocaleString("en")} characters.` : "Long text is split into sentences and joined into one file."}
            </span>
            <span className={cn("text-muted-foreground shrink-0 font-mono tabular-nums", tooLong && "text-destructive")}>
              {characters.toLocaleString("en")}
              {maxCharacters > 0 ? ` / ${maxCharacters.toLocaleString("en")}` : ""}
            </span>
          </div>

          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="tts-language">Language</Label>
              <LanguageSelect
                id="tts-language"
                value={selected?.code ?? ""}
                onChange={(code) => {
                  setLanguage(code);
                  setVoice(DEFAULT_VOICE);
                }}
                languages={available}
                placeholder={languages.isPending ? "Loading languages…" : "Choose a language"}
                disabled={busy || available.length === 0}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="tts-voice">Voice</Label>
              <Select value={voice} onValueChange={setVoice} disabled={busy || voices.length === 0}>
                <SelectTrigger id="tts-voice" className="h-11 w-full rounded-xl">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value={DEFAULT_VOICE}>
                    {selected && voices.length === 0 ? "Standard voice" : "Default voice"}
                  </SelectItem>
                  {voices.map((item) => (
                    <SelectItem key={item.id} value={item.id}>
                      {item.name}
                      <span className="text-muted-foreground"> · {item.gender}</span>
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label id="tts-speed-label">Speed</Label>
              <ToggleGroup
                type="single"
                variant="outline"
                aria-labelledby="tts-speed-label"
                value={activeSpeed}
                onValueChange={(next) => {
                  if (next) setSpeed(next as SpeechSpeed);
                }}
                disabled={busy}
                className="w-full"
              >
                {SPEEDS.map((item) => (
                  <ToggleGroupItem key={item} value={item} className="h-11 flex-1 capitalize">
                    {item}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            </div>
            <div className="space-y-2">
              <Label id="tts-format-label">File format</Label>
              <ToggleGroup
                type="single"
                variant="outline"
                aria-labelledby="tts-format-label"
                value={activeFormat ?? ""}
                onValueChange={(next) => {
                  if (next) setFormat(next as AudioFormat);
                }}
                disabled={busy || formats.length === 0}
                className="w-full"
              >
                {formats.map((item) => (
                  <ToggleGroupItem key={item} value={item} className="h-11 flex-1 uppercase">
                    {item}
                  </ToggleGroupItem>
                ))}
              </ToggleGroup>
            </div>
          </div>
          {languages.isError ? (
            <p className="text-muted-foreground mt-3 text-xs">
              The language list could not be loaded from the server.
            </p>
          ) : languages.data ? (
            <p className="text-muted-foreground mt-3 text-xs">
              {available.length} languages available with the installed speech model (
              <span className="font-mono">{languages.data.model}</span>).
            </p>
          ) : null}

          <div className="mt-6 flex flex-wrap gap-2">
            <Button
              type="button"
              size="lg"
              className="bg-brand-gradient shadow-glow rounded-xl"
              disabled={!canGenerate}
              onClick={() => void generate()}
            >
              {busy ? <Loader2 className="animate-spin" /> : <Volume2 />}
              {busy ? "Generating…" : "Generate speech"}
            </Button>
            {busy ? (
              <Button type="button" size="lg" variant="outline" className="rounded-xl" onClick={() => abortRef.current?.abort()}>
                Cancel
              </Button>
            ) : null}
          </div>
        </Panel>

        <Panel delay={0.08} className="min-h-80">
          <PanelTitle>Audio</PanelTitle>
          {phase.name === "generating" ? (
            <div className="flex flex-col items-center gap-3 py-12 text-center" role="status">
              <Loader2 className="text-primary size-8 animate-spin" />
              <p className="font-medium">Generating speech…</p>
              <p className="text-muted-foreground max-w-xs text-sm">
                {formatClock(elapsed)} elapsed. Long text, and the first run after the server
                starts, take longer.
              </p>
            </div>
          ) : phase.name === "done" ? (
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex flex-col gap-4">
              <AudioPlayer
                src={ttsAudioUrl(phase.result)}
                label="generated speech"
                unavailableMessage="This audio is no longer on the server. Generate it again."
              />
              <Button
                type="button"
                variant="outline"
                className="rounded-xl"
                disabled={downloading}
                onClick={() => void download(phase.result)}
              >
                {downloading ? <Loader2 className="animate-spin" /> : <Download />}
                Download {phase.result.audio_format.toUpperCase()}
              </Button>
              <dl className="grid grid-cols-2 gap-3">
                <Stat label="Language">{phase.result.language.name}</Stat>
                <Stat label="Voice">{phase.result.voice?.name ?? "Standard"}</Stat>
                <Stat label="Audio length">{formatDuration(phase.result.audio_duration_seconds)}</Stat>
                <Stat label="Processing time">{formatDuration(phase.result.processing_duration_seconds)}</Stat>
              </dl>
              <p className="text-muted-foreground text-xs">
                {phase.result.characters.toLocaleString("en")} characters · {phase.result.sample_rate / 1000} kHz ·
                model <span className="font-mono">{phase.result.model}</span>
              </p>
            </motion.div>
          ) : phase.name === "error" ? (
            <Notice
              tone="error"
              title="The speech could not be generated"
              action={
                <Button size="sm" variant="outline" onClick={() => void generate()} disabled={!canGenerate}>
                  Try again
                </Button>
              }
            >
              {phase.message}
            </Notice>
          ) : (
            <div className="text-muted-foreground flex flex-col items-center gap-3 py-14 text-center">
              <Volume2 className="size-8 opacity-50" />
              <p className="max-w-xs text-sm">
                The audio appears here once you enter text and press Generate speech.
              </p>
            </div>
          )}
        </Panel>
      </div>
    </>
  );
}

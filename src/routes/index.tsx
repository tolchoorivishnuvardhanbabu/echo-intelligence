import { createFileRoute, Link } from "@tanstack/react-router";
import { formatDistanceToNow } from "date-fns";
import { motion } from "framer-motion";
import { ArrowRight, AudioLines, Volume2 } from "lucide-react";

import { Panel, PanelTitle } from "@/components/common/Panel";
import { ServerOfflineNotice } from "@/components/common/ServerOfflineNotice";
import { Skeleton } from "@/components/ui/skeleton";
import { transcriptionLanguages, translationTargets } from "@/config/languages";
import { useHealth, useHistory, useSttLanguages, useTtsLanguages } from "@/hooks/queries";
import type { HistoryItem } from "@/types/api";

const DESCRIPTION =
  "Transcribe and translate audio, and turn text into natural speech, in English and Indian languages, on your own server.";

// The home route ships no og:image, so serve-time hosting can inject the
// project's social preview (explicit og:image or latest screenshot).
export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Dashboard — Speech Intelligence" },
      { name: "description", content: DESCRIPTION },
      { property: "og:title", content: "Speech Intelligence" },
      { property: "og:description", content: DESCRIPTION },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Dashboard,
});

const ACTIONS = [
  {
    to: "/speech-to-text",
    icon: AudioLines,
    title: "Speech to Text",
    text: "Upload a recording. The language is detected, the speech transcribed and, if you want, translated.",
  },
  {
    to: "/text-to-speech",
    icon: Volume2,
    title: "Text to Speech",
    text: "Type or paste text and get natural-sounding audio to play and download.",
  },
] as const;

function Figure({ label, value }: { label: string; value: number | undefined }) {
  return (
    <div className="bg-card shadow-soft rounded-2xl border p-5">
      <p className="text-muted-foreground text-sm">{label}</p>
      {value === undefined ? (
        <Skeleton className="mt-2 h-9 w-16" />
      ) : (
        <p className="font-display mt-1 text-4xl font-semibold tabular-nums">{value}</p>
      )}
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 py-2.5 text-sm">
      <dt className="text-muted-foreground shrink-0">{label}</dt>
      <dd className="min-w-0 truncate text-right font-medium">{children}</dd>
    </div>
  );
}

function activityTitle(item: HistoryItem): string {
  return item.kind === "stt" ? item.data.filename : item.data.text;
}

function activityDetail(item: HistoryItem): string {
  if (item.kind === "tts") return `Speech in ${item.data.language.name}`;
  const spoken = item.data.detected_source_language.name;
  return item.data.translated_transcription && item.data.target_language
    ? `${spoken} → ${item.data.target_language.name}`
    : `Transcribed from ${spoken}`;
}

function Dashboard() {
  const health = useHealth();
  const stt = useSttLanguages();
  const tts = useTtsLanguages();
  const recent = useHistory(undefined, 5, 0);
  const sttTotal = useHistory("stt", 1, 0);
  const ttsTotal = useHistory("tts", 1, 0);
  const offline = health.isError;
  const figure = (value: number | undefined) => (offline ? 0 : value);

  return (
    <>
      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.45, ease: "easeOut" }}
        className="bg-card shadow-soft relative overflow-hidden rounded-3xl border"
      >
        <div className="bg-aurora absolute inset-0" aria-hidden />
        <div className="relative px-6 py-10 sm:px-10 sm:py-14">
          <p className="text-primary font-mono text-xs font-medium tracking-widest uppercase">
            AI-Based Speech Intelligence System
          </p>
          <h1 className="mt-3 max-w-2xl text-4xl leading-[1.05] font-semibold sm:text-5xl">
            Speech and text, <span className="text-brand-gradient">in every language you work in.</span>
          </h1>
          <p className="text-muted-foreground mt-4 max-w-xl text-base leading-relaxed">
            Transcribe and translate recordings, or turn text into speech, with open models running
            on your own server.
          </p>
          <div className="mt-8 grid gap-4 md:grid-cols-2">
            {ACTIONS.map((action) => (
              <Link
                key={action.to}
                to={action.to}
                className="group bg-background/70 hover:border-primary/50 hover:shadow-glow flex gap-4 rounded-2xl border p-5 backdrop-blur-sm transition-all hover:-translate-y-0.5"
              >
                <span className="bg-brand-gradient text-primary-foreground flex size-12 shrink-0 items-center justify-center rounded-xl">
                  <action.icon className="size-5" />
                </span>
                <span className="min-w-0">
                  <span className="font-display flex items-center gap-2 text-lg font-semibold">
                    {action.title}
                    <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" />
                  </span>
                  <span className="text-muted-foreground mt-1 block text-sm leading-relaxed">
                    {action.text}
                  </span>
                </span>
              </Link>
            ))}
          </div>
        </div>
      </motion.section>

      <ServerOfflineNotice className="mt-6" />

      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Figure label="Transcriptions" value={figure(sttTotal.data?.total)} />
        <Figure label="Speech files generated" value={figure(ttsTotal.data?.total)} />
        <Figure
          label="Languages transcribed"
          value={figure(stt.data ? transcriptionLanguages(stt.data.languages).length : undefined)}
        />
        <Figure
          label="Languages spoken"
          value={figure(tts.data ? tts.data.languages.length : undefined)}
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
        <Panel delay={0.05}>
          <div className="flex items-start justify-between gap-3">
            <PanelTitle hint="The latest work saved on the server.">Recent activity</PanelTitle>
            <Link to="/history" className="text-primary shrink-0 text-sm font-medium hover:underline">
              View all
            </Link>
          </div>
          {offline ? (
            <p className="text-muted-foreground py-6 text-sm">
              Activity shows here once the server is running.
            </p>
          ) : recent.isPending ? (
            <div className="space-y-3">
              {[0, 1, 2].map((row) => (
                <Skeleton key={row} className="h-12 w-full rounded-xl" />
              ))}
            </div>
          ) : !recent.data || recent.data.items.length === 0 ? (
            <p className="text-muted-foreground py-6 text-sm">
              Nothing yet. Your transcriptions and generated speech will be listed here.
            </p>
          ) : (
            <ul className="divide-y">
              {recent.data.items.map((item) => {
                const Icon = item.kind === "stt" ? AudioLines : Volume2;
                return (
                  <li key={item.id} className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 py-3">
                    <span className="bg-primary/10 text-primary flex size-9 items-center justify-center rounded-lg">
                      <Icon className="size-4" />
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium">{activityTitle(item)}</span>
                      <span className="text-muted-foreground block truncate text-xs">
                        {activityDetail(item)}
                      </span>
                    </span>
                    <span className="text-muted-foreground shrink-0 text-xs">
                      {formatDistanceToNow(new Date(item.created_at), { addSuffix: true })}
                    </span>
                  </li>
                );
              })}
            </ul>
          )}
        </Panel>

        <Panel delay={0.1}>
          <PanelTitle hint="What your server reports right now.">Server and models</PanelTitle>
          {offline ? (
            <p className="text-muted-foreground py-6 text-sm">The server is not answering.</p>
          ) : !health.data ? (
            <div className="space-y-3">
              {[0, 1, 2, 3].map((row) => (
                <Skeleton key={row} className="h-6 w-full" />
              ))}
            </div>
          ) : (
            <dl className="divide-y">
              <Row label="Status">
                {health.data.ready ? "Ready" : "FFmpeg is missing"} · v{health.data.version}
              </Row>
              <Row label="Runs on">
                {health.data.device.toUpperCase()} ({health.data.compute_type})
              </Row>
              <Row label="Recognition model">
                <span className="font-mono text-xs">{health.data.stt.model ?? "—"}</span>
              </Row>
              <Row label="Translation">
                <span className="font-mono text-xs">
                  {health.data.translation.engines?.join(", ") || "turned off"}
                </span>
              </Row>
              <Row label="Speech model">
                <span className="font-mono text-xs">{health.data.tts.model ?? "—"}</span>
              </Row>
              <Row label="Translates into">
                {stt.data ? `${translationTargets(stt.data.languages).length} languages` : "—"}
              </Row>
              <Row label="Upload limit">
                {health.data.limits.max_upload_mb ?? "—"} MB · {health.data.limits.max_audio_minutes ?? "—"} min
              </Row>
            </dl>
          )}
        </Panel>
      </div>
    </>
  );
}

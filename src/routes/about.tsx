import { createFileRoute } from "@tanstack/react-router";
import { AudioLines, Languages, ShieldCheck, Volume2 } from "lucide-react";

import { PageHeader } from "@/components/common/PageHeader";
import { Panel, PanelTitle } from "@/components/common/Panel";
import { useHealth, useTtsLanguages } from "@/hooks/queries";
import { ACCEPTED_AUDIO_EXTENSIONS } from "@/lib/audio";

const DESCRIPTION =
  "How the AI-Based Speech Intelligence System works: the models behind it, the steps a recording goes through, and what it is licensed for.";

export const Route = createFileRoute("/about")({
  head: () => ({
    meta: [
      { title: "About — Speech Intelligence" },
      { name: "description", content: DESCRIPTION },
      { property: "og:title", content: "About — Speech Intelligence" },
      { property: "og:description", content: DESCRIPTION },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: AboutPage,
});

const PARTS = [
  {
    icon: AudioLines,
    title: "Speech recognition",
    text: "Faster-Whisper listens to the recording, works out which language is spoken and writes the transcript with timestamps.",
  },
  {
    icon: Languages,
    title: "Translation",
    text: "When you pick another output language, the transcript is translated sentence by sentence. By default this uses NLLB-200.",
  },
  {
    icon: Volume2,
    title: "Speech generation",
    text: "Text is cleaned up, split into sentences and spoken by a neural voice, then joined into one MP3 or WAV file. By default this uses MMS-TTS.",
  },
  {
    icon: ShieldCheck,
    title: "Your own server",
    text: "All models run on the FastAPI server you start yourself. Uploads are deleted after processing and generated audio after a set time.",
  },
] as const;

const STT_STEPS = [
  "The file's format, size and length are checked.",
  "FFmpeg converts it to clean 16 kHz mono audio.",
  "The spoken language is detected automatically.",
  "The speech is transcribed.",
  "If asked, the transcript is translated.",
];
const TTS_STEPS = [
  "The text's length and language are checked.",
  "Numbers and symbols are written out; long text is split.",
  "Each part is spoken by the speech model.",
  "The parts are joined and encoded as MP3 or WAV.",
  "The audio is ready to play and download.",
];

function Steps({ steps }: { steps: string[] }) {
  return (
    <ol className="space-y-3">
      {steps.map((step, index) => (
        <li key={step} className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 text-sm">
          <span className="bg-primary/10 text-primary flex size-6 items-center justify-center rounded-full font-mono text-xs font-medium">
            {index + 1}
          </span>
          <span className="leading-6">{step}</span>
        </li>
      ))}
    </ol>
  );
}

function AboutPage() {
  const health = useHealth();
  const tts = useTtsLanguages();
  const models = health.data
    ? [
        { label: "Speech recognition", value: health.data.stt.model },
        { label: "Translation", value: health.data.translation.engines?.join(", ") },
        { label: "Speech generation", value: health.data.tts.model ?? tts.data?.model },
      ]
    : null;

  return (
    <>
      <PageHeader
        eyebrow="About"
        title="AI-Based Speech Intelligence System"
        description="An internship project that brings multilingual speech recognition, translation and speech generation together in one application."
      />

      <div className="grid gap-4 sm:grid-cols-2">
        {PARTS.map((part, index) => (
          <Panel key={part.title} delay={index * 0.05}>
            <span className="bg-brand-gradient text-primary-foreground mb-4 flex size-11 items-center justify-center rounded-xl">
              <part.icon className="size-5" />
            </span>
            <h2 className="text-lg font-semibold">{part.title}</h2>
            <p className="text-muted-foreground mt-2 text-sm leading-relaxed">{part.text}</p>
          </Panel>
        ))}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel>
          <PanelTitle>What happens to a recording</PanelTitle>
          <Steps steps={STT_STEPS} />
        </Panel>
        <Panel delay={0.05}>
          <PanelTitle>What happens to your text</PanelTitle>
          <Steps steps={TTS_STEPS} />
        </Panel>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel>
          <PanelTitle hint="Reported by your server right now.">Models in use</PanelTitle>
          {models ? (
            <dl className="divide-y">
              {models.map((model) => (
                <div key={model.label} className="flex items-center justify-between gap-4 py-2.5 text-sm">
                  <dt className="text-muted-foreground shrink-0">{model.label}</dt>
                  <dd className="min-w-0 truncate font-mono text-xs">{model.value || "turned off"}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="text-muted-foreground text-sm">
              {health.isError
                ? "Start the speech server to see which models it has loaded."
                : "Asking the server…"}
            </p>
          )}
          <p className="text-muted-foreground mt-4 text-sm">
            Audio formats accepted: {ACCEPTED_AUDIO_EXTENSIONS.map((ext) => ext.toUpperCase()).join(", ")}.
          </p>
        </Panel>
        <Panel delay={0.05}>
          <PanelTitle>Licences</PanelTitle>
          <ul className="text-muted-foreground space-y-3 text-sm leading-relaxed">
            <li>
              <span className="text-foreground font-medium">Faster-Whisper</span> and the Whisper
              models are MIT-licensed.
            </li>
            <li>
              <span className="text-foreground font-medium">NLLB-200</span> and{" "}
              <span className="text-foreground font-medium">MMS-TTS</span>, the defaults, are
              licensed CC-BY-NC 4.0: research and non-commercial use only.
            </li>
            <li>
              For commercial use the server can be switched to IndicTrans2 and M2M-100 for
              translation and Parler-TTS for speech in its configuration.
            </li>
          </ul>
        </Panel>
      </div>
    </>
  );
}

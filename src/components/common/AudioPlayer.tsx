import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { formatClock } from "@/lib/audio";

/** Plays one audio address: the user's own file, or audio the server generated. */
export function AudioPlayer({
  src,
  label,
  unavailableMessage = "This audio can't be played.",
}: {
  src: string;
  label: string;
  unavailableMessage?: string;
}) {
  const audioRef = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setPlaying(false);
    setTime(0);
    setDuration(0);
    setFailed(false);
  }, [src]);

  function toggle() {
    const audio = audioRef.current;
    if (!audio) return;
    if (audio.paused) void audio.play().catch((error: unknown) => {
      // Pausing while play() is starting rejects it with AbortError, not a broken file.
      if (!(error instanceof DOMException && error.name === "AbortError")) setFailed(true);
    });
    else audio.pause();
  }

  return (
    <div className="bg-muted/60 flex items-center gap-3 rounded-xl border p-3">
      <audio
        ref={audioRef}
        src={src}
        preload="metadata"
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onEnded={() => setPlaying(false)}
        onTimeUpdate={(event) => setTime(event.currentTarget.currentTime)}
        onLoadedMetadata={(event) => {
          const value = event.currentTarget.duration;
          setDuration(Number.isFinite(value) ? value : 0);
        }}
        onDurationChange={(event) => {
          const value = event.currentTarget.duration;
          setDuration(Number.isFinite(value) ? value : 0);
        }}
        onError={() => setFailed(true)}
      />
      {failed ? (
        <p className="text-muted-foreground px-1 py-1.5 text-sm">{unavailableMessage}</p>
      ) : (
        <>
          <Button
            type="button"
            size="icon"
            onClick={toggle}
            aria-label={playing ? `Pause ${label}` : `Play ${label}`}
            className="size-10 shrink-0 rounded-full"
          >
            {playing ? <Pause /> : <Play className="translate-x-px" />}
          </Button>
          <Slider
            aria-label={`Position in ${label}`}
            min={0}
            max={duration || 1}
            step={0.05}
            value={[Math.min(time, duration || 1)]}
            disabled={duration === 0}
            onValueChange={(values) => {
              const next = values[0];
              const audio = audioRef.current;
              if (audio && typeof next === "number") {
                audio.currentTime = next;
                setTime(next);
              }
            }}
            className="min-w-0 flex-1"
          />
          <span className="text-muted-foreground shrink-0 font-mono text-xs tabular-nums">
            {formatClock(time)} / {formatClock(duration)}
          </span>
        </>
      )}
    </div>
  );
}

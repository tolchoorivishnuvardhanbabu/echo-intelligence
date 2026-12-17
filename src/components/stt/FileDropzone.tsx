import { FileAudio, UploadCloud, X } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { AUDIO_ACCEPT, formatBytes } from "@/lib/audio";
import { cn } from "@/lib/utils";

export function FileDropzone({
  file,
  onSelect,
  onClear,
  disabled,
  maxUploadMb,
  maxAudioMinutes,
}: {
  file: File | null;
  onSelect: (file: File) => void;
  onClear: () => void;
  disabled: boolean;
  maxUploadMb: number;
  maxAudioMinutes: number | null;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const input = (
    <input
      ref={inputRef}
      type="file"
      accept={AUDIO_ACCEPT}
      className="sr-only"
      aria-label="Audio file"
      data-testid="audio-file-input"
      disabled={disabled}
      onChange={(event) => {
        const picked = event.target.files?.[0];
        if (picked) onSelect(picked);
        event.target.value = "";
      }}
    />
  );

  if (file) {
    return (
      <div className="bg-muted/50 grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 rounded-xl border p-3">
        {input}
        <span className="bg-primary/10 text-primary flex size-11 items-center justify-center rounded-lg">
          <FileAudio className="size-5" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold">{file.name}</p>
          <p className="text-muted-foreground text-xs">{formatBytes(file.size)}</p>
        </div>
        <div className="flex shrink-0 gap-1">
          <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={() => inputRef.current?.click()}>
            Replace
          </Button>
          <Button type="button" variant="ghost" size="icon" disabled={disabled} onClick={onClear} aria-label="Remove file">
            <X />
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        const dropped = event.dataTransfer.files[0];
        if (!disabled && dropped) onSelect(dropped);
      }}
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-colors",
        dragging ? "border-primary bg-primary/10" : "border-input bg-muted/30",
      )}
    >
      {input}
      <span className="bg-brand-gradient text-primary-foreground shadow-glow flex size-14 items-center justify-center rounded-2xl">
        <UploadCloud className="size-6" />
      </span>
      <div>
        <p className="font-semibold">Drop an audio file here</p>
        <p className="text-muted-foreground mt-1 text-sm">
          MP3, WAV, M4A, AAC or OGG · up to {maxUploadMb} MB
          {maxAudioMinutes ? ` · up to ${maxAudioMinutes} minutes` : ""}
        </p>
      </div>
      <Button type="button" variant="outline" disabled={disabled} onClick={() => inputRef.current?.click()}>
        Choose a file
      </Button>
    </div>
  );
}

import { cn } from "@/lib/utils";

/** The waveform mark, matching public/favicon.svg. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "bg-brand-gradient shadow-glow flex size-9 shrink-0 items-center justify-center gap-[3px] rounded-xl",
        className,
      )}
    >
      {[10, 18, 24, 14].map((height, index) => (
        <span
          key={index}
          className="bg-primary-foreground w-[3px] rounded-full"
          style={{ height }}
        />
      ))}
    </span>
  );
}

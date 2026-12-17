import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { LanguageInfo } from "@/types/api";

const NONE = "__none__";

/**
 * A language picker. It only ever lists what the caller passes in, and callers pass only
 * languages the server reported for that feature.
 */
export function LanguageSelect({
  id,
  value,
  onChange,
  languages,
  placeholder,
  noneLabel,
  disabled,
}: {
  id?: string;
  /** Language code; "" means the "none" choice. */
  value: string;
  onChange: (code: string) => void;
  languages: LanguageInfo[];
  placeholder: string;
  /** When set, a first choice with this label that stands for no language. */
  noneLabel?: string;
  disabled?: boolean;
}) {
  const known = languages.some((language) => language.code === value);
  const selected = known ? value : noneLabel ? NONE : "";
  return (
    <Select
      value={selected}
      onValueChange={(next) => onChange(next === NONE ? "" : next)}
      disabled={disabled ?? false}
    >
      <SelectTrigger {...(id ? { id } : {})} className="h-11 w-full rounded-xl">
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent className="max-h-80">
        {noneLabel ? <SelectItem value={NONE}>{noneLabel}</SelectItem> : null}
        {languages.map((language) => (
          <SelectItem key={language.code} value={language.code}>
            {language.name}
            {language.native_name && language.native_name !== language.name ? (
              <span className="text-muted-foreground"> · {language.native_name}</span>
            ) : null}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

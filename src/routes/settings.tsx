import { useQueryClient } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { CheckCircle2, Loader2, Monitor, Moon, PlugZap, Sun } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { toast } from "sonner";

import { LanguageSelect } from "@/components/common/LanguageSelect";
import { Notice } from "@/components/common/Notice";
import { PageHeader } from "@/components/common/PageHeader";
import { Panel, PanelTitle } from "@/components/common/Panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { translationTargets } from "@/config/languages";
import { useHealth, useSttLanguages, useTtsLanguages } from "@/hooks/queries";
import { resetSettings, updateSettings, useSettings } from "@/lib/settings";
import { setTheme, useThemeChoice, type ThemeChoice } from "@/lib/theme";
import { errorMessage, getApiBaseUrl, getDefaultApiBaseUrl } from "@/services/api";
import { fetchHealth } from "@/services/healthService";
import type { AudioFormat, SpeechSpeed } from "@/types/api";

export const Route = createFileRoute("/settings")({
  head: () => ({
    meta: [
      { title: "Settings — Speech Intelligence" },
      { name: "description", content: "Choose the speech server address, the theme and your default languages." },
      { property: "og:title", content: "Settings — Speech Intelligence" },
      { property: "og:description", content: "Choose the speech server address, the theme and your default languages." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: SettingsPage,
});

const THEMES: Array<{ value: ThemeChoice; label: string; icon: typeof Sun }> = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

function SettingsPage() {
  const settings = useSettings();
  const theme = useThemeChoice();
  const health = useHealth();
  const stt = useSttLanguages();
  const tts = useTtsLanguages();
  const queryClient = useQueryClient();

  const [address, setAddress] = useState("");
  const [testing, setTesting] = useState(false);
  const [testError, setTestError] = useState<string | null>(null);
  useEffect(() => setAddress(settings.apiBaseUrl), [settings.apiBaseUrl]);

  async function saveAddress(event: FormEvent) {
    event.preventDefault();
    const value = address.trim();
    if (value !== "" && !/^https?:\/\/.+/i.test(value)) {
      setTestError("Enter a full address that starts with http:// or https://.");
      return;
    }
    updateSettings({ apiBaseUrl: value });
    setTesting(true);
    setTestError(null);
    try {
      const base = getApiBaseUrl();
      const result = await queryClient.fetchQuery({
        queryKey: ["health", base],
        queryFn: ({ signal }) => fetchHealth(signal),
        staleTime: 0,
        retry: false,
      });
      toast.success(`Connected to the server (version ${result.version})`);
    } catch (error) {
      setTestError(errorMessage(error));
    } finally {
      setTesting(false);
    }
  }

  const targets = translationTargets(stt.data?.languages ?? []);
  const speechLanguages = tts.data?.languages ?? [];

  return (
    <>
      <PageHeader
        eyebrow="Settings"
        title="Settings"
        description="These choices are saved in this browser."
      />
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel className="lg:col-span-2">
          <PanelTitle hint="The address where your FastAPI speech server is running.">
            Speech server
          </PanelTitle>
          <form onSubmit={(event) => void saveAddress(event)} className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="min-w-0 flex-1 space-y-2">
              <Label htmlFor="server-address">Server address</Label>
              <Input
                id="server-address"
                type="url"
                inputMode="url"
                value={address}
                onChange={(event) => setAddress(event.target.value)}
                placeholder={getDefaultApiBaseUrl()}
                className="h-11 rounded-xl font-mono text-sm"
              />
            </div>
            <Button type="submit" size="lg" className="rounded-xl" disabled={testing}>
              {testing ? <Loader2 className="animate-spin" /> : <PlugZap />}
              Save and test
            </Button>
          </form>
          <p className="text-muted-foreground mt-2 text-xs">
            Leave it empty to use {getDefaultApiBaseUrl()}.
          </p>
          <div className="mt-4">
            {testError ? (
              <Notice tone="error" title="The connection failed">
                {testError}
              </Notice>
            ) : health.data ? (
              <p className="text-success flex items-center gap-2 text-sm font-medium">
                <CheckCircle2 className="size-4" />
                Connected · version {health.data.version} · running on {health.data.device.toUpperCase()}
              </p>
            ) : health.isError ? (
              <Notice tone="error" title="The server is not answering">
                {errorMessage(health.error)}
              </Notice>
            ) : null}
          </div>
        </Panel>

        <Panel delay={0.05}>
          <PanelTitle hint="System follows your device's setting.">Appearance</PanelTitle>
          <ToggleGroup
            type="single"
            variant="outline"
            aria-label="Theme"
            value={theme}
            onValueChange={(next) => {
              if (next) setTheme(next as ThemeChoice);
            }}
            className="w-full"
          >
            {THEMES.map((item) => (
              <ToggleGroupItem key={item.value} value={item.value} className="h-11 flex-1 gap-2">
                <item.icon className="size-4" />
                {item.label}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </Panel>

        <Panel delay={0.1}>
          <PanelTitle hint="Preselected when you open each screen. Only languages your server supports are listed.">
            Defaults
          </PanelTitle>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="default-target">Transcript output language</Label>
              <LanguageSelect
                id="default-target"
                value={settings.defaultTargetLanguage}
                onChange={(code) => updateSettings({ defaultTargetLanguage: code })}
                languages={targets}
                placeholder="Keep the spoken language"
                noneLabel="Keep the spoken language"
                disabled={!stt.data}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="default-speech">Speech language</Label>
              <LanguageSelect
                id="default-speech"
                value={settings.defaultTtsLanguage}
                onChange={(code) => updateSettings({ defaultTtsLanguage: code })}
                languages={speechLanguages}
                placeholder="No default"
                noneLabel="No default"
                disabled={!tts.data}
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label id="default-format-label">Audio file format</Label>
                <ToggleGroup
                  type="single"
                  variant="outline"
                  aria-labelledby="default-format-label"
                  value={settings.ttsFormat}
                  onValueChange={(next) => {
                    if (next) updateSettings({ ttsFormat: next as AudioFormat });
                  }}
                  className="w-full"
                >
                  <ToggleGroupItem value="mp3" className="h-11 flex-1">MP3</ToggleGroupItem>
                  <ToggleGroupItem value="wav" className="h-11 flex-1">WAV</ToggleGroupItem>
                </ToggleGroup>
              </div>
              <div className="space-y-2">
                <Label id="default-speed-label">Speech speed</Label>
                <ToggleGroup
                  type="single"
                  variant="outline"
                  aria-labelledby="default-speed-label"
                  value={settings.ttsSpeed}
                  onValueChange={(next) => {
                    if (next) updateSettings({ ttsSpeed: next as SpeechSpeed });
                  }}
                  className="w-full"
                >
                  {(["slow", "normal", "fast"] as const).map((item) => (
                    <ToggleGroupItem key={item} value={item} className="h-11 flex-1 capitalize">
                      {item}
                    </ToggleGroupItem>
                  ))}
                </ToggleGroup>
              </div>
            </div>
          </div>
          <Button
            type="button"
            variant="ghost"
            className="mt-6"
            onClick={() => {
              resetSettings();
              setTestError(null);
              toast.success("Settings were reset");
            }}
          >
            Reset all settings
          </Button>
        </Panel>
      </div>
    </>
  );
}

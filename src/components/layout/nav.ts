import { AudioLines, History, Info, LayoutDashboard, Settings, Volume2 } from "lucide-react";

export const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/speech-to-text", label: "Speech to Text", icon: AudioLines },
  { to: "/text-to-speech", label: "Text to Speech", icon: Volume2 },
  { to: "/history", label: "History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
  { to: "/about", label: "About", icon: Info },
] as const;

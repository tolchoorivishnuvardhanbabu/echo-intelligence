import { Link } from "@tanstack/react-router";
import { MotionConfig } from "framer-motion";
import { Menu } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";

import { BrandMark } from "./BrandMark";
import { NAV_ITEMS } from "./nav";
import { ServerStatus } from "./ServerStatus";
import { ThemeToggle } from "./ThemeToggle";

function Brand() {
  return (
    <Link to="/" className="flex items-center gap-3">
      <BrandMark />
      <span className="min-w-0 leading-tight">
        <span className="font-display block truncate text-[15px] font-semibold tracking-tight">
          Speech Intelligence
        </span>
        <span className="text-muted-foreground block truncate text-xs">Multilingual AI speech</span>
      </span>
    </Link>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-1">
      {NAV_ITEMS.map((item) => (
        <Link
          key={item.to}
          to={item.to}
          activeOptions={{ exact: item.to === "/" }}
          {...(onNavigate ? { onClick: onNavigate } : {})}
          className="text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors"
          activeProps={{
            className: "bg-sidebar-accent !text-sidebar-accent-foreground shadow-soft",
            "aria-current": "page",
          }}
        >
          <item.icon className="size-[18px] shrink-0" />
          {item.label}
        </Link>
      ))}
    </nav>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <MotionConfig reducedMotion="user">
      <div className="bg-background min-h-screen lg:pl-64">
        <aside className="bg-sidebar fixed inset-y-0 left-0 hidden w-64 flex-col border-r px-4 py-5 lg:flex">
          <Brand />
          <div className="mt-8 flex-1">
            <NavLinks />
          </div>
          <p className="text-muted-foreground px-3 text-xs leading-relaxed">
            Runs on your own server with open models. Nothing is sent to a third party.
          </p>
        </aside>

        <header className="bg-background/80 sticky top-0 z-30 flex h-16 items-center gap-3 border-b px-4 backdrop-blur-md sm:px-6 lg:px-10">
          <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open menu">
                <Menu className="size-5" />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="bg-sidebar w-72 px-4 py-5">
              <SheetTitle className="sr-only">Menu</SheetTitle>
              <SheetDescription className="sr-only">Pages of the app</SheetDescription>
              <Brand />
              <div className="mt-8">
                <NavLinks onNavigate={() => setMenuOpen(false)} />
              </div>
            </SheetContent>
          </Sheet>
          <div className="min-w-0 lg:hidden">
            <span className="font-display block truncate text-sm font-semibold">
              Speech Intelligence
            </span>
          </div>
          <div className="ml-auto flex shrink-0 items-center gap-2">
            <ServerStatus />
            <ThemeToggle />
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl px-4 py-8 sm:px-6 lg:px-10 lg:py-10">
          {children}
        </main>
      </div>
    </MotionConfig>
  );
}

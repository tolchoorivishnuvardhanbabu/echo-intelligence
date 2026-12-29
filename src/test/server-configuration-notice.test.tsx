import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { ServerOfflineNotice } from "@/components/common/ServerOfflineNotice";

vi.mock("@tanstack/react-router", async (importOriginal) => ({
  ...await importOriginal<typeof import("@tanstack/react-router")>(),
  useHydrated: () => true,
}));

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("shows missing deployment configuration without a visitor URL control or network request", async () => {
  vi.stubEnv("VITE_API_BASE_URL", "");
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  render(
    <QueryClientProvider client={client}>
      <ServerOfflineNotice />
    </QueryClientProvider>,
  );
  expect(await screen.findByText("Speech server configuration is missing or invalid")).toBeVisible();
  expect(screen.getByText(/The application owner must set VITE_API_BASE_URL/)).toBeVisible();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(fetch).not.toHaveBeenCalled();
  client.clear();
});
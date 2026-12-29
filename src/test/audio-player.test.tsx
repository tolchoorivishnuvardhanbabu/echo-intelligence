import { fireEvent, render, screen, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { AudioPlayer } from "@/components/common/AudioPlayer";

beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("keeps playback controls when starting playback is interrupted by pause", async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockRejectedValue(new DOMException("Paused", "AbortError"));
  render(<AudioPlayer src="/speech.mp3" label="generated speech" />);
  fireEvent.click(screen.getByRole("button", { name: "Play generated speech" }));
  await waitFor(() => expect(play).toHaveBeenCalledOnce());
  expect(screen.getByRole("button", { name: "Play generated speech" })).toBeVisible();
  expect(screen.queryByText("This audio can't be played.")).not.toBeInTheDocument();
});

it("shows an error when playback really fails", async () => {
  vi.spyOn(HTMLMediaElement.prototype, "play").mockRejectedValue(new DOMException("Unsupported", "NotSupportedError"));
  render(<AudioPlayer src="/speech.mp3" label="generated speech" />);
  fireEvent.click(screen.getByRole("button", { name: "Play generated speech" }));
  expect(await screen.findByText("This audio can't be played.")).toBeVisible();
});
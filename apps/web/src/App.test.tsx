import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the live engine version from the API", async () => {
  vi.stubGlobal("fetch", async () =>
    new Response(
      JSON.stringify({ status: "ok", api_version: "0.1", engine_version: "9.9.9", supported_languages: ["python"] }),
    ),
  );
  render(<App />);
  expect(await screen.findByText("9.9.9")).toBeTruthy();
});

it("shows an error state when the API is down", async () => {
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("offline");
  });
  render(<App />);
  expect((await screen.findByRole("alert")).textContent).toContain("unreachable");
});

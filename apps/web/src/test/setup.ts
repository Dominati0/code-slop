import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { resetHealthCache } from "../lib/useHealth";
import { resetMethodologyCache } from "../lib/useMethodology";

window.scrollTo = () => {}; // jsdom does not implement scrolling

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  sessionStorage.clear();
  resetMethodologyCache();
  resetHealthCache();
  window.history.pushState({}, "", "/");
});

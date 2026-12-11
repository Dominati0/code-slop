// Every AI action goes through this gate: it explains what will be sent where,
// and the action stays disabled until the user agrees. Agreement lasts for the
// browser session and is tied to the destination it was given for.
import { useState, type ReactNode } from "react";
import { BROWSER_ENGINE } from "../lib/api";
import { useHealth } from "../lib/useHealth";
import type { AIStatus } from "../lib/types";

const CONSENT_KEY = "codeslop.ai-consent.v1";

function hasConsent(destination: string): boolean {
  try {
    return sessionStorage.getItem(CONSENT_KEY) === destination;
  } catch {
    return false;
  }
}

function saveConsent(destination: string | null): void {
  try {
    if (destination) sessionStorage.setItem(CONSENT_KEY, destination);
    else sessionStorage.removeItem(CONSENT_KEY);
  } catch {
    // storage disabled: consent is asked again next time
  }
}

interface Props {
  /** Rendered once AI is available and the user has agreed. */
  children: (ai: AIStatus) => ReactNode;
  /** Shown instead when the server has no AI provider. */
  unavailable?: ReactNode;
}

export function AIGate({ children, unavailable }: Props) {
  const health = useHealth();
  const ai = health.kind === "ok" ? health.data.ai : null;
  const [agreed, setAgreed] = useState(() => (ai?.destination ? hasConsent(ai.destination) : false));

  if (health.kind === "loading") return null;
  if (!ai?.enabled || !ai.destination) {
    return (
      <>
        {unavailable ?? (BROWSER_ENGINE ? (
          <p className="text-xs text-neutral-500">
            AI features need the Code Slop server; this in-browser version keeps your code on your computer and does
            static analysis only.
          </p>
        ) : (
          <p className="text-xs text-neutral-500">
            AI features are off on this server. Static analysis does not need them. To enable them, set{" "}
            <code className="font-mono">CODESLOP_AI_PROVIDER</code> on the API (see the docs).
          </p>
        ))}
      </>
    );
  }
  const consented = agreed || hasConsent(ai.destination);
  return (
    <div className="space-y-3">
      <div className="border border-neutral-300 px-3 py-2 text-xs leading-5 text-neutral-700">
        <p>
          AI features send this code and its analysis report to a third party:{" "}
          <span className="font-semibold">{ai.destination}</span>, model <span className="font-mono">{ai.model}</span>.
          Their data policies apply. Do not send secrets or code you may not share. AI output is checked by the engine,
          but it can still be wrong.
        </p>
        <label className="mt-2 flex items-center gap-2">
          <input
            type="checkbox"
            checked={consented}
            onChange={(e) => {
              saveConsent(e.target.checked ? ai.destination : null);
              setAgreed(e.target.checked);
            }}
          />
          I agree to send this code to {ai.destination}.
        </label>
      </div>
      {consented && children(ai)}
    </div>
  );
}

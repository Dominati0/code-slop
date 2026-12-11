/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "browser" for the static build, where the engine runs in the page (Pyodide) instead of the API. */
  readonly VITE_ENGINE?: string;
}

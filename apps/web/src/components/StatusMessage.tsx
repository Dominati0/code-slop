export function ErrorMessage({ message }: { message: string }) {
  return (
    <p role="alert" className="border border-black px-3 py-2 text-sm">
      <span className="font-mono font-semibold">error</span> {message}
    </p>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <p className="font-mono text-sm text-neutral-500" aria-live="polite">
      {label}
    </p>
  );
}

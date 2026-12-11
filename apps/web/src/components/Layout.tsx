import type { ReactNode } from "react";
import { BROWSER_ENGINE } from "../lib/api";
import { GITHUB_URL } from "../lib/links";
import { Link, usePathname } from "../lib/router";

const NAV = [
  { href: "/analyze", label: "Analyzer" },
  { href: "/report", label: "Report" },
  { href: "/lab", label: "Lab" },
  { href: "/docs", label: "Docs" },
];

export function Layout({ children }: { children: ReactNode }) {
  const path = usePathname();
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-neutral-200">
        <nav className="mx-auto flex h-12 max-w-7xl items-center gap-6 px-4 text-sm" aria-label="Main">
          <Link href="/" className="font-mono font-semibold tracking-tight">
            code slop
          </Link>
          <div className="flex gap-5">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={path === item.href ? "page" : undefined}
                className={path === item.href ? "text-black underline underline-offset-4" : "text-neutral-500 hover:text-black"}
              >
                {item.label}
              </Link>
            ))}
          </div>
          <a href={GITHUB_URL} className="ml-auto text-neutral-500 hover:text-black" rel="noreferrer" target="_blank">
            GitHub
          </a>
        </nav>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-neutral-200">
        <p className="mx-auto max-w-7xl px-4 py-4 font-mono text-xs text-neutral-500">
          Less code. Less complexity. Better engineering. · MIT licensed
          {BROWSER_ENGINE && " · Runs in your browser: your code is never uploaded"}
        </p>
      </footer>
    </div>
  );
}

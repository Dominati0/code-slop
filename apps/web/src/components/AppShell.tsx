// Workspace layout for the application pages: a slim sidebar on desktop, a top bar on small screens.
import { BookOpen, Code2, FileText, FlaskConical, LayoutGrid } from "lucide-react";
import type { ReactNode } from "react";
import { GITHUB_URL } from "../lib/links";
import { Link, usePathname } from "../lib/router";
import { GithubMark } from "./ui/GithubMark";
import { Logo } from "./ui/Logo";
import { ThemeToggle } from "./ui/ThemeToggle";

const NAV = [
  { href: "/analyze", label: "Analyzer", icon: Code2 },
  { href: "/dashboard", label: "Dashboard", icon: LayoutGrid },
  { href: "/report", label: "Report", icon: FileText },
  { href: "/lab", label: "Lab", icon: FlaskConical },
  { href: "/docs", label: "Docs", icon: BookOpen },
];

export function AppShell({ children }: { children: ReactNode }) {
  const path = usePathname().replace(/\/+$/, "");
  return (
    <div className="flex min-h-screen flex-col bg-bg md:h-screen md:flex-row md:overflow-hidden">
      <aside className="hidden w-[60px] shrink-0 flex-col items-center border-r border-line bg-surface py-3 md:flex xl:w-52 xl:items-stretch xl:px-3">
        <div className="mb-5 flex justify-center xl:justify-start xl:px-1.5">
          <span className="xl:hidden">
            <Logo compact />
          </span>
          <span className="hidden xl:inline">
            <Logo />
          </span>
        </div>
        <nav className="flex flex-col gap-0.5" aria-label="Workspace">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = path === href;
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                title={label}
                className={`group relative flex h-9 items-center gap-2.5 rounded-md px-2.5 text-[13px] transition-colors ${
                  active ? "bg-raised text-fg shadow-[inset_0_0_0_1px_var(--cs-line)]" : "text-muted hover:bg-raised/60 hover:text-fg"
                }`}
              >
                <Icon size={16} strokeWidth={1.75} />
                <span className="hidden xl:inline">{label}</span>
                {active && <span className="absolute -left-3 top-2 h-5 w-[2px] rounded-full bg-fg xl:-left-3" aria-hidden />}
              </Link>
            );
          })}
        </nav>
        <div className="mt-auto flex flex-col items-center gap-1 xl:flex-row xl:justify-between xl:px-1">
          <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="grid h-8 w-8 place-items-center rounded-md text-muted hover:bg-raised hover:text-fg" aria-label="GitHub" title="GitHub">
            <GithubMark />
          </a>
          <ThemeToggle />
        </div>
      </aside>

      <header className="sticky top-0 z-30 border-b border-line bg-bg/90 backdrop-blur md:hidden">
        <div className="flex h-12 items-center gap-3 px-4">
          <Logo />
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-2 text-[13px]" aria-label="Workspace">
          {NAV.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={`flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 ${path === href ? "bg-surface text-fg" : "text-muted"}`}
            >
              <Icon size={14} strokeWidth={1.75} />
              {label}
            </Link>
          ))}
        </nav>
      </header>

      <main className="min-w-0 flex-1 md:overflow-y-auto">{children}</main>
    </div>
  );
}

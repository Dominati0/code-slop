// Layout of the public pages (landing, docs): a minimal top bar and a quiet footer.
import { ArrowUpRight, Menu, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { BROWSER_ENGINE } from "../lib/api";
import { GITHUB_URL } from "../lib/links";
import { Link, usePathname } from "../lib/router";
import { button } from "./ui/button";
import { Logo } from "./ui/Logo";
import { ThemeToggle } from "./ui/ThemeToggle";

const NAV = [
  { href: "/#product", label: "Product" },
  { href: "/#features", label: "Features" },
  { href: "/docs", label: "Documentation" },
];

export function SiteLayout({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => setOpen(false), [path]);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div className="flex min-h-screen flex-col">
      <header
        className={`sticky top-0 z-40 border-b transition-colors duration-200 ${
          scrolled || open ? "border-line bg-bg/85 backdrop-blur-md" : "border-transparent bg-transparent"
        }`}
      >
        <nav className="mx-auto flex h-14 max-w-6xl items-center gap-8 px-5" aria-label="Main">
          <Logo />
          <div className="hidden items-center gap-6 text-[13px] md:flex">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={path === item.href ? "page" : undefined}
                className="text-muted transition-colors hover:text-fg aria-[current=page]:text-fg"
              >
                {item.label}
              </Link>
            ))}
            <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-muted transition-colors hover:text-fg">
              GitHub <ArrowUpRight size={12} />
            </a>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <ThemeToggle />
            <Link href="/analyze" className={button("primary", "md", "hidden sm:inline-flex")}>
              Get started
            </Link>
            <button
              type="button"
              className="grid h-8 w-8 place-items-center rounded-md text-muted hover:bg-surface hover:text-fg md:hidden"
              aria-label={open ? "Close menu" : "Open menu"}
              aria-expanded={open}
              onClick={() => setOpen((o) => !o)}
            >
              {open ? <X size={16} /> : <Menu size={16} />}
            </button>
          </div>
        </nav>
        {open && (
          <div className="cs-rise border-t border-line px-5 pb-5 md:hidden">
            {[...NAV, { href: GITHUB_URL, label: "GitHub" }].map((item) => (
              <Link key={item.href} href={item.href} className="block border-b border-line py-3 text-sm text-soft">
                {item.label}
              </Link>
            ))}
            <Link href="/analyze" className={button("primary", "lg", "mt-4 w-full")}>
              Get started
            </Link>
          </div>
        )}
      </header>
      <main className="flex-1">{children}</main>
      <SiteFooter />
    </div>
  );
}

function SiteFooter() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 text-[13px] sm:grid-cols-[1.4fr_1fr_1fr_1fr]">
        <div className="space-y-3">
          <Logo />
          <p className="max-w-xs text-muted">
            Static analysis that explains itself. MIT licensed.
            {BROWSER_ENGINE && " This site runs the engine in your browser: your code is never uploaded."}
          </p>
        </div>
        <FooterColumn
          title="Product"
          links={[
            ["Analyzer", "/analyze"],
            ["Dashboard", "/dashboard"],
            ["Optimization Lab", "/lab"],
          ]}
        />
        <FooterColumn
          title="Learn"
          links={[
            ["Documentation", "/docs"],
            ["Scoring", `${GITHUB_URL}/blob/main/docs/scoring.md`],
            ["Panduan (ID)", `${GITHUB_URL}/blob/main/docs/panduan.md`],
          ]}
        />
        <FooterColumn
          title="Source"
          links={[
            ["GitHub", GITHUB_URL],
            ["Releases", `${GITHUB_URL}/releases`],
            ["Changelog", `${GITHUB_URL}/blob/main/CHANGELOG.md`],
          ]}
        />
      </div>
    </footer>
  );
}

function FooterColumn({ title, links }: { title: string; links: [string, string][] }) {
  return (
    <div>
      <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-faint">{title}</p>
      <ul className="mt-3 space-y-2">
        {links.map(([label, href]) => (
          <li key={label}>
            <Link href={href} className="text-muted transition-colors hover:text-fg" {...(href.startsWith("http") ? { target: "_blank", rel: "noreferrer" } : {})}>
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

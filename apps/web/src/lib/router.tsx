// A minimal history-API router: four static routes do not justify a dependency.
import { useEffect, useState, type AnchorHTMLAttributes, type MouseEvent } from "react";

const NAVIGATE_EVENT = "codeslop:navigate";
// The app may be served under a sub-path (GitHub Pages: /code-slop/). Routes stay "/analyze" etc.
const BASE = import.meta.env.BASE_URL.replace(/\/+$/, "");

export function withBase(to: string): string {
  return BASE + to;
}

function currentRoute(): string {
  const path = window.location.pathname;
  return BASE && path.startsWith(BASE) ? path.slice(BASE.length) || "/" : path;
}

export function navigate(to: string): void {
  const [, hash] = to.split("#");
  if (to !== currentRoute() + window.location.hash) {
    window.history.pushState({}, "", withBase(to));
    window.dispatchEvent(new Event(NAVIGATE_EVENT));
  }
  if (hash) {
    // the target section may only exist after the new page renders
    window.requestAnimationFrame?.(() => document.getElementById(hash)?.scrollIntoView({ behavior: "smooth", block: "start" }));
  } else {
    window.scrollTo?.(0, 0);
  }
}

export function usePathname(): string {
  const [path, setPath] = useState(currentRoute());
  useEffect(() => {
    const update = () => setPath(currentRoute());
    window.addEventListener("popstate", update);
    window.addEventListener(NAVIGATE_EVENT, update);
    return () => {
      window.removeEventListener("popstate", update);
      window.removeEventListener(NAVIGATE_EVENT, update);
    };
  }, []);
  return path;
}

export function Link({ href, onClick, ...rest }: AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }) {
  const handle = (event: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(event);
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) return;
    if (!href.startsWith("/")) return; // external links behave normally
    event.preventDefault();
    navigate(href);
  };
  return <a href={href.startsWith("/") ? withBase(href) : href} onClick={handle} {...rest} />;
}

import { AppShell } from "./components/AppShell";
import { SiteLayout } from "./components/SiteLayout";
import { button } from "./components/ui/button";
import { AnalysisProvider } from "./lib/analysis";
import { Link, usePathname } from "./lib/router";
import { ThemeProvider } from "./lib/theme";
import Analyzer from "./pages/Analyzer";
import Dashboard from "./pages/Dashboard";
import Docs from "./pages/Docs";
import Lab from "./pages/Lab";
import Landing from "./pages/Landing";
import Report from "./pages/Report";

// Application pages get the workspace shell; the public pages get the site header and footer.
const APP_ROUTES: Record<string, () => React.JSX.Element> = {
  "/analyze": Analyzer,
  "/dashboard": Dashboard,
  "/report": Report,
  "/lab": Lab,
};
const SITE_ROUTES: Record<string, () => React.JSX.Element> = {
  "/": Landing,
  "/docs": Docs,
};

function NotFound() {
  return (
    <div className="mx-auto max-w-4xl px-5 py-28">
      <p className="font-mono text-xs text-faint">404</p>
      <h1 className="mt-2 text-2xl font-semibold tracking-tight">Page not found</h1>
      <Link href="/" className={button("secondary", "md", "mt-6")}>
        Go home
      </Link>
    </div>
  );
}

export default function App() {
  const path = usePathname().replace(/\/+$/, "") || "/";
  const AppPage = APP_ROUTES[path];
  const SitePage = SITE_ROUTES[path] ?? NotFound;
  return (
    <ThemeProvider>
      <AnalysisProvider>
        {AppPage ? (
          <AppShell>
            <AppPage />
          </AppShell>
        ) : (
          <SiteLayout>
            <SitePage />
          </SiteLayout>
        )}
      </AnalysisProvider>
    </ThemeProvider>
  );
}

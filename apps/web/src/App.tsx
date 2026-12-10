import { Layout } from "./components/Layout";
import { AnalysisProvider } from "./lib/analysis";
import { Link, usePathname } from "./lib/router";
import Analyzer from "./pages/Analyzer";
import Docs from "./pages/Docs";
import Lab from "./pages/Lab";
import Landing from "./pages/Landing";
import Report from "./pages/Report";

const ROUTES: Record<string, () => React.JSX.Element> = {
  "/": Landing,
  "/analyze": Analyzer,
  "/report": Report,
  "/lab": Lab,
  "/docs": Docs,
};

function NotFound() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-20">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link href="/" className="mt-4 inline-block underline underline-offset-4">
        Go home
      </Link>
    </div>
  );
}

export default function App() {
  const path = usePathname().replace(/\/+$/, "") || "/";
  const Page = ROUTES[path] ?? NotFound;
  return (
    <AnalysisProvider>
      <Layout>
        <Page />
      </Layout>
    </AnalysisProvider>
  );
}

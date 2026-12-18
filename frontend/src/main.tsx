import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import "./index.css";
import Home from "./pages/Home";
import JobPage from "./pages/JobPage";
import DemoPage from "./pages/DemoPage";

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh flex flex-col">
      <header className="border-b border-line/70">
        <div className="mx-auto max-w-6xl px-5 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-baseline gap-2 group">
            <span className="font-display text-2xl font-[650] tracking-tight">Andaaz Se</span>
            <span className="font-hindi text-lg text-carrot">अंदाज़ से</span>
          </Link>
          <nav className="text-sm text-muted">
            <Link to="/" className="hover:text-ink transition-colors">
              New recipe
            </Link>
          </nav>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-line/70 py-6 text-center text-xs text-muted">
        Built on AWS: S3, Step Functions, Lambda, Transcribe, Bedrock (Amazon Nova), Strands Agents, DynamoDB.
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Shell>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/jobs/:jobId" element={<JobPage />} />
          {import.meta.env.DEV && <Route path="/demo" element={<DemoPage />} />}
        </Routes>
      </Shell>
    </BrowserRouter>
  </StrictMode>,
);

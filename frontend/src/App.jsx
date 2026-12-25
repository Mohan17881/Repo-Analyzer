import { useState, lazy, Suspense } from "react";
import { MotionConfig, motion } from "motion/react";
import { Terminal, ArrowUpRight, RotateCcw } from "lucide-react";
import { siGithub } from "simple-icons";
import { Logo } from "./UI";
import { Hero, Loader } from "./Hero";
import { analyze } from "./api";
import "./App.css";
const Report = lazy(() => import("./Report"));
export default function App() {
  const [url, setUrl] = useState(""),
    [report, setReport] = useState(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [quota, setQuota] = useState("");
  async function run() {
    const match = url
      .trim()
      .match(
        /^(?:https?:\/\/)?(?:www\.)?github\.com\/([\w-]+)\/([\w.-]+?)\/?(?:[?#].*)?$/i,
      );
    if (!match || /^\.+$/.test(match[2]))
      return setError(
        "Enter a public repository URL like github.com/facebook/react.",
      );
    setError("");
    setBusy(true);
    window.scrollTo({ top: 0, behavior: "instant" });
    try {
      const data = await analyze(
        "https://github.com/" +
          match[1] +
          "/" +
          match[2].replace(/\.git$/i, ""),
      );
      setReport(data);
      setQuota(
        Number.isInteger(data.remaining_requests)
          ? data.remaining_requests + " / " + data.rate_limit + " left"
          : "",
      );
    } catch (e) {
      setQuota("");
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <MotionConfig reducedMotion="user">
      <header className="row split">
        <a href="./" className="row brand">
          <Terminal size={38} strokeWidth={3} />
          Repo Analyzer
        </a>
        <div className="row">
          {quota && <small>{quota}</small>}
          {report ? (
            <button
              onClick={() => {
                setReport(null);
                setUrl("");
                history.replaceState(null, "", location.pathname);
                window.scrollTo(0, 0);
              }}
            >
              <RotateCcw size={16} />
              New analysis
            </button>
          ) : (
            <a
              className="btn"
              href="https://github.com/Mohan17881/Repo-Analyzer"
              aria-label="Source on GitHub"
            >
              <Logo icon={siGithub} />
              <span>Source</span>
              <ArrowUpRight size={17} />
            </a>
          )}
        </div>
      </header>
      <main>
        {busy ? (
          <Loader url={url} />
        ) : report ? (
          <Suspense fallback={<p role="status">Opening report…</p>}>
            <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <Report data={report} />
            </motion.div>
          </Suspense>
        ) : (
          <Hero {...{ url, setUrl, error, setError, run }} />
        )}
      </main>
      <footer className="row split">
        <span>Built by <b>Mohana Krishna Doddi</b></span>
        <div className="row">
          <a href="https://www.linkedin.com/in/mohana-krishna-doddi-620108379/" target="_blank" rel="noopener noreferrer">
            LinkedIn <ArrowUpRight size={16} aria-hidden="true" />
          </a>
          <a href="https://github.com/Mohan17881" target="_blank" rel="noopener noreferrer">
            GitHub <ArrowUpRight size={16} aria-hidden="true" />
          </a>
        </div>
      </footer>
    </MotionConfig>
  );
}

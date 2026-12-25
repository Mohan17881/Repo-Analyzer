import { useEffect, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import {
  ArrowRight,
  Command,
  Terminal,
  GitBranch,
  FileCode,
  Braces,
  Layers,
  FileText,
} from "lucide-react";

function Scanner() {
  const reduce = useReducedMotion();
  return (
    <div
      className="art"
      aria-hidden="true"
      onPointerMove={(e) => {
        if (reduce || e.pointerType !== "mouse" || innerWidth < 900) return;
        const box = e.currentTarget.getBoundingClientRect();
        e.currentTarget.style.setProperty(
          "--x",
          ((e.clientX - box.left) / box.width - 0.5) * 22 + "px",
        );
        e.currentTarget.style.setProperty(
          "--y",
          ((e.clientY - box.top) / box.height - 0.5) * 22 + "px",
        );
      }}
    >
      <svg
        viewBox="0 0 520 470"
        fill="none"
        stroke="#141414"
        strokeWidth="5"
        strokeLinejoin="round"
        strokeLinecap="round"
      >
        <defs>
          <pattern id="dots" width="7" height="7" patternUnits="userSpaceOnUse">
            <circle fill="black" stroke="none" cx="3" cy="3" r="1.3" />
          </pattern>
        </defs>
        <ellipse
          cx="258"
          cy="407"
          rx="182"
          ry="20"
          fill="url(#dots)"
          stroke="none"
        />
        {[
          "M55 232V122H205V202",
          "M259 161V56H415",
          "M367 225H476V330",
          "M66 368H148V275",
        ].map((d) => (
          <g key={d}>
            <path d={d} strokeDasharray="6 9" strokeWidth="3" />
            <circle r="5" fill="black">
              {!reduce && (
                <animateMotion path={d} dur="4s" repeatCount="indefinite" />
              )}
            </circle>
          </g>
        ))}
        {[GitBranch, FileCode, Layers, FileText].map((Icon, i) => (
          <g
            key={i}
            transform={
              [
                "translate(20 70) rotate(-10)",
                "translate(375 12) rotate(10)",
                "translate(431 300) rotate(9)",
                "translate(14 338) rotate(-9)",
              ][i]
            }
          >
            <g className="float" style={{ animationDelay: -i + "s" }}>
              <rect x="5" y="6" width="68" height="67" fill="black" />
              <rect
                width="68"
                height="67"
                fill={["#B7E4A8", "#fff", "#FF666B", "#C4B5FD"][i]}
              />
              <Icon x="14" y="13" size={40} />
            </g>
          </g>
        ))}
        <g transform="rotate(-6 243 250)">
          <path fill="black" d="M98 363V126H219L250 160H405V378H98Z" />
          <path fill="#ffd22c" d="M91 361V116H213L244 149H394V361Z" />
          <g className="float">
            <path fill="#C4B5FD" d="M151 253V105H322V253Z" />
            <g transform="rotate(13 270 185)">
              <path fill="white" d="M186 272V80H313L353 120V272Z" />
              <path fill="#B7E4A8" d="M313 80V120H353Z" />
              <Braces x="203" y="101" size="46" />
              <path d="M215 166H305M215 185H267" strokeWidth="8" />
            </g>
          </g>
          <path fill="black" d="M98 377L70 195H420L403 377Z" />
          <path fill="#FFE500" d="M85 366L61 187H411L391 366Z" />
          <path d="M82 204H177" stroke="white" strokeWidth="8" />
          <g fill="#141414">
            <ellipse cx="165" cy="259" rx="8" ry="19" />
            <ellipse cx="235" cy="259" rx="8" ry="19" />
          </g>
          <path d="M166 297Q199 333 235 297" strokeWidth="8" />
          <path stroke="#FF666B" d="M134 284h19M246 284h19" strokeWidth="10" />
        </g>
        <g className="lens">
          <path d="M359 310L436 394" strokeWidth="44" />
          <path d="M359 310L431 388" stroke="#C4B5FD" strokeWidth="30" />
          <circle cx="336" cy="280" r="73" fill="black" />
          <circle cx="331" cy="273" r="73" fill="#C4B5FD" />
          <circle cx="331" cy="273" r="57" fill="#fff" />
          <path
            d="M311 258l-16 15 16 15m40-30 16 15-16 15m-13-39-14 48"
            strokeWidth="7"
          />
          <path className="scan" d="M296 273H366" stroke="#ff666b" />
        </g>
        <path
          d="M470 136v46m-23-23h46M155 27v38m-19-19h38M40 270v29m-14-14h28"
          strokeWidth="6"
        />
      </svg>
    </div>
  );
}
export function Hero({ url, setUrl, run, error, setError }) {
  return (
    <section className="hero">
      <div className="pitch">
        <small className="eyebrow row">
          <Command size={16} /> GitHub repository analyzer
        </small>
        <h1>
          {["KNOW ANY", "REPOSITORY", "IN"].map((word, i) => (
            <span className="mask" key={word}>
              <span style={{ animationDelay: 180 + i * 90 + "ms" }}>
                {word}
                {i === 2 && (
                  <>
                    {" "}
                    <strong>SECONDS.</strong>
                  </>
                )}
              </span>
            </span>
          ))}
        </h1>
        <p>
          Paste a public GitHub URL to explore the tech stack, file structure,
          and setup steps in one AI-powered report.
        </p>
      </div>
      <Scanner />
      <div className="entry">
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            run();
          }}
        >
          <Terminal size={30} strokeWidth={3} />
          <input
            aria-label="GitHub repository URL"
            aria-invalid={!!error}
            autoCapitalize="none"
            spellCheck="false"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
              setError("");
            }}
            placeholder="github.com/owner/repo"
          />
          <motion.button
            whileTap={{ scale: 0.96 }}
            transition={{ type: "spring", stiffness: 400 }}
          >
            {error ? "Retry" : "RUN"} <ArrowRight strokeWidth={3} />
          </motion.button>
        </form>
        {error && <p role="alert">{error}</p>}
        <div className="examples row">
          <small>Try one</small>
          {["facebook/react", "pallets/flask", "golang/go"].map((repo) => (
            <button
              key={repo}
              onClick={(e) => {
                setError("");
                setUrl("https://github.com/" + repo);
                e.currentTarget
                  .closest(".entry")
                  .querySelector("input")
                  .focus();
              }}
            >
              {repo}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
const messages = [
  "Reading the repository…",
  "Investigating the codebase…",
  "Looking for dependencies…",
  "Exploring project structure…",
  "Preparing your repository dossier…",
];
export function Loader({ url }) {
  const [time, set] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const id = setInterval(
      () => set(Math.floor((Date.now() - start) / 1000)),
      1000,
    );
    return () => clearInterval(id);
  }, []);
  return (
    <section className="loading">
      <Scanner />
      <small>{url}</small>
      <h2 role="status" key={Math.floor(time / 5)}>
        {messages[Math.floor(time / 5) % messages.length]}
      </h2>
      <small>Analysis in progress · {time}s elapsed</small>
    </section>
  );
}

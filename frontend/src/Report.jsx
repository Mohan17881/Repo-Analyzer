import { motion, useReducedMotion } from "motion/react";
import {
  Star,
  GitFork,
  GitBranch,
  ArrowUpRight,
  FileJson,
  Code,
  Package,
} from "lucide-react";
import {
  siReact,
  siGo,
  siPython,
  siJavascript,
  siTypescript,
  siFastapi,
  siDjango,
  siFlask,
  siRust,
  siVite,
  siNodedotjs,
  siSpringboot,
  siPhp,
  siRuby,
  siHtml5,
  siDocker,
  siNpm,
  siVuedotjs,
  siNextdotjs,
  siExpress,
} from "simple-icons";
import { CopyButton, Logo } from "./UI";
import { buildTree } from "./tree";
import { Explorer, Architecture } from "./Files";
import { Setup, MarkdownReport } from "./Guide";
import "./report.css";
const icons = [
  siReact,
  siGo,
  siPython,
  siJavascript,
  siTypescript,
  siFastapi,
  siDjango,
  siFlask,
  siRust,
  siVite,
  siNodedotjs,
  siSpringboot,
  siPhp,
  siRuby,
  siHtml5,
  siDocker,
  siNpm,
  siVuedotjs,
  siNextdotjs,
  siExpress,
];
const descriptions = {
  react: "Component-based UI library",
  go: "Compiled programming language",
  python: "General-purpose scripting language",
  javascript: "Web and runtime scripting",
  typescript: "JavaScript with static types",
  fastapi: "Python API framework",
  django: "Full-stack Python framework",
  flask: "Lightweight Python web framework",
  rust: "Systems programming language",
  vite: "Development server and build tool",
  express: "Node.js web framework",
  springboot: "Java application framework",
  nextjs: "React application framework",
  vuejs: "Reactive UI framework",
  npm: "JavaScript package manager",
};
const normalize = (s) =>
  s.toLowerCase().replaceAll(".", "").replaceAll(" ", "");
function TechStack({ detected: d }) {
  const groups = [
    ["Languages", d.languages, Code, "Programming language"],
    ["Frameworks", d.frameworks, Package, "Framework or library"],
    ["Manifests", d.manifests, FileJson, "Dependency or build file"],
    [
      "Package manager",
      [d.package_manager].filter(Boolean),
      Package,
      "Dependency installer",
    ],
  ].filter((g) => g[1]?.length);
  return (
    <div className="stack">
      {groups.length ? (
        groups.map(([name, values, Icon, desc]) => (
          <div className="group" key={name}>
            <h3>{name}</h3>
            <div className="row">
              {values.map((v) => {
                const key = normalize(v),
                  icon = icons.find((i) => normalize(i.title) === key);
                return (
                  <div className="tech row" key={v}>
                    <b>{icon ? <Logo size={27} icon={icon} /> : <Icon />}</b>
                    <div>
                      {v}
                      <small>{descriptions[key] || desc}</small>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        ))
      ) : (
        <p>No stack detected.</p>
      )}
    </div>
  );
}
const links = [
  "Overview",
  "Tech Stack",
  "Architecture",
  "Files",
  "Setup",
  "AI Insights",
];
const slug = (s) => s.toLowerCase().replace(" ", "-");
function Section({ index, children }) {
  const reduce = useReducedMotion();
  return (
    <motion.section
      id={slug(links[index])}
      initial={reduce ? false : { opacity: 0, y: 14 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.36 }}
    >
      {index > 0 && <h2>{links[index]}</h2>}
      {children}
    </motion.section>
  );
}
function summaryOf(data) {
  const overview = data.ai_report?.match(
    /^#{1,4}\s*(?:\d+[.)] +)?(?:project |repository )?(?:overview|summary)\s*\n+([^\n]+)/im,
  )?.[1];
  if (
    overview &&
    /^[\w*]/.test(overview) &&
    overview.split(/\s+/).length <= 90 &&
    !overview.includes("|")
  )
    return overview.replace(/[*`]/g, "");
  return data.repo.description;
}
export default function Report({ data }) {
  const { repo: r, detected, notes = [], ai_report } = data;
  const full =
    r.full_name || r.html_url?.split("/").slice(3, 5).join("/") || "";
  const base = /^[\w-]+\/[\w.-]+$/.test(full)
    ? "https://github.com/" + full
    : null;
  const summary = summaryOf(data),
    tree = buildTree(data);
  return (
    <article>
      <nav aria-label="Report sections" className="row">
        {links.map((name) => (
          <a href={"#" + slug(name)} key={name}>
            {name}
          </a>
        ))}
      </nav>
      <Section index={0}>
        <div>
          <small>{full.split("/")[0]}</small>
          <h1>{r.name || full}</h1>
          {r.description !== summary && <p>{r.description}</p>}
          <div className="stats row">
            <Star fill="#FFE500" />
            {r.stars?.toLocaleString()} stars <GitFork />
            {r.forks?.toLocaleString()} forks{" "}
            {r.language && (
              <>
                <Code />
                {r.language}
              </>
            )}
            {r.default_branch && (
              <>
                <GitBranch />
                {r.default_branch}
              </>
            )}
          </div>
          {base && (
            <a className="btn" href={base}>
              View on GitHub <ArrowUpRight size={18} />
            </a>
          )}
        </div>
        <aside>
          <h3>THE REPO IN ONE NOTE</h3>
          <p>{summary || "No overview or repository description available."}</p>
          {summary && <CopyButton value={summary} label="Copy summary" />}
        </aside>
      </Section>
      {notes.map((n) => (
        <p key={n} className="notice">
          {n}
        </p>
      ))}
      <div className="pair">
        <Section index={1}>
          <TechStack detected={detected} />
        </Section>
        <Section index={2}>
          <Architecture root={tree} name={r.name} />
        </Section>
      </div>
      <div className="pair lower">
        <Section index={3}>
          <Explorer
            {...{ tree, base }}
            branch={r.default_branch}
            manifests={detected.manifests}
          />
        </Section>
        <Section index={4}>
          <Setup steps={data.run_locally} base={base} />
        </Section>
      </div>
      <Section index={5}>
        <MarkdownReport text={ai_report} />
      </Section>
    </article>
  );
}

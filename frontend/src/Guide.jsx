import Markdown from "react-markdown";
import gfm from "remark-gfm";
import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import javascript from "highlight.js/lib/languages/javascript";
import typescript from "highlight.js/lib/languages/typescript";
import python from "highlight.js/lib/languages/python";
import json from "highlight.js/lib/languages/json";
import go from "highlight.js/lib/languages/go";
import "highlight.js/styles/github-dark.css";
import { CopyButton } from "./UI";
for (const [name, grammar] of Object.entries({
  bash,
  javascript,
  typescript,
  python,
  json,
  go,
}))
  hljs.registerLanguage(name, grammar);
function Snippet({ text, language }) {
  const html =
    hljs.getLanguage(language) && hljs.highlight(text, { language }).value;
  return (
    <div className="snippet">
      <div className="row split">
        <small>{language}</small>
        <CopyButton value={text} />
      </div>
      <pre tabIndex={0}>
        {html ? (
          <code dangerouslySetInnerHTML={{ __html: html }} />
        ) : (
          <code>{text}</code>
        )}
      </pre>
    </div>
  );
}
export function Setup({ steps = [], base }) {
  const commands = steps
    .map((s) =>
      base
        ? s
            .replaceAll("<repo-url>", base)
            .replaceAll("<repo-folder>", "./" + base.split("/").pop())
        : s,
    )
    .filter((s) => !/<[^>]+>/.test(s));
  return (
    <>
      <p>
        {commands.length
          ? "Suggested commands. Check the README and review scripts before running them."
          : "Check the repository README for setup instructions."}
      </p>
      {commands.length > 1 && (
        <CopyButton value={commands.join("\n")} label="Copy all commands" />
      )}
      <ol>
        {commands.map((text, i) => (
          <li key={i}>
            <Snippet text={text} language="bash" />
          </li>
        ))}
      </ol>
    </>
  );
}
// Group only top-level headings in the parsed syntax tree, leaving fences intact.
function sections() {
  return (root) => {
    const depth = root.children.some((n) => n.depth === 2) ? 2 : 1;
    const output = [];
    let group;
    for (const node of root.children) {
      if (node.type === "heading" && node.depth === depth) {
        group = {
          type: "section",
          data: { hName: "details", hProperties: { open: true } },
          children: [{ ...node, type: "label", data: { hName: "summary" } }],
        };
        output.push(group);
      } else if (group) group.children.push(node);
      else output.push(node);
    }
    root.children = output;
  };
}
const components = {
  table: ({ children }) => (
    <div className="table" tabIndex={0}>
      <table>{children}</table>
    </div>
  ),
  pre: ({ children }) => (
    <Snippet
      language={children.props.className?.split("language-")[1] || "text"}
      text={String(children.props.children).replace(/\n$/, "")}
    />
  ),
  img: ({ alt }) => <span>{alt}</span>,
};
export function MarkdownReport({ text }) {
  return (
    <div className="markdown">
      <Markdown remarkPlugins={[gfm, sections]} components={components}>
        {text || "AI report unavailable."}
      </Markdown>
    </div>
  );
}

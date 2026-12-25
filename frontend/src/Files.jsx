import { useState } from "react";
import {
  Folder,
  FolderOpen,
  FileCode,
  FileText,
  FileJson,
  File,
  ArrowUpRight,
  ChevronRight,
} from "lucide-react";
const directory = (n) => n.type === "dir" || n.kids.size > 0;
const children = (n) =>
  Array.from(n.kids.values()).sort(
    (a, b) =>
      Number(directory(b)) - Number(directory(a)) ||
      a.name.localeCompare(b.name),
  );
function flatten(n) {
  return children(n).flatMap((c) => [c, ...flatten(c)]);
}
export function Explorer({ tree, base, branch, manifests = [] }) {
  const [open, set] = useState([]),
    [search, filter] = useState("");
  const all = flatten(tree),
    query = search.trim().toLowerCase();
  const matches = all.filter(
    (n) => !directory(n) && n.name.toLowerCase().includes(query),
  );
  function render(n, depth = 0) {
    const expanded = open.includes(n.path);
    const Icon = directory(n)
      ? expanded
        ? FolderOpen
        : Folder
      : /\.json$/i.test(n.name)
        ? FileJson
        : /\.(md|txt)$/i.test(n.name)
          ? FileText
          : n.type === "file"
            ? FileCode
            : File;
    const href =
      base &&
      branch &&
      base +
        "/" +
        (n.type === "file" ? "blob" : "tree") +
        "/" +
        encodeURIComponent(branch) +
        "/" +
        n.path.split("/").map(encodeURIComponent).join("/");
    const label = (
      <>
        <Icon size={18} fill={directory(n) ? "#FFE500" : "white"} />
        <span>{query ? n.path : n.name}</span>
      </>
    );
    return (
      <div
        key={n.path}
        className="node"
        style={{ "--indent": Math.min(depth * 16, 96) + "px" }}
      >
        {directory(n) ? (
          <>
            <button
              aria-expanded={expanded}
              onClick={() =>
                set(
                  expanded
                    ? open.filter((k) => k !== n.path)
                    : [...open, n.path],
                )
              }
            >
              <ChevronRight size={14} />
              {label}
            </button>
            {expanded && (
              <div className="branch">
                {children(n).map((c) => render(c, depth + 1))}
                {!n.kids.size && <small>No children returned</small>}
              </div>
            )}
          </>
        ) : (
          <div className={manifests.includes(n.name) ? "manifest" : ""}>
            {href ? (
              <a href={href} target="_blank" rel="noreferrer">
                {label}
                <ArrowUpRight size={14} />
              </a>
            ) : (
              <span className="row">{label}</span>
            )}
          </div>
        )}
      </div>
    );
  }
  return (
    <>
      <small>
        {all.filter((n) => n.type === "file").length} confirmed files ·{" "}
        {all.length} paths
      </small>
      <input
        type="search"
        placeholder="Search by file name"
        aria-label="Search by file name"
        value={search}
        onChange={(e) => filter(e.target.value)}
      />
      {query ? (
        <small role="status">{matches.length} matching paths</small>
      ) : (
        <div className="row">
          <button onClick={() => set(all.filter(directory).map((n) => n.path))}>
            Expand all
          </button>
          <button onClick={() => set([])}>Collapse all</button>
        </div>
      )}
      <div className="tree">
        {(query ? matches : children(tree)).map((n) => render(n))}
      </div>
    </>
  );
}
export function Architecture({ root, name }) {
  const folders = children(root).filter(directory);
  return (
    <>
      <p>
        {folders.length
          ? "Top-level directories and their immediate contents."
          : "No top-level directories returned."}{" "}
        Runtime connections are unavailable.
      </p>
      {!!folders.length && (
        <div className="diagram">
          <b className="row">
            <Folder />
            {name || "Root"}
          </b>
          {folders.map((n) => (
            <div className="edge" key={n.path}>
              <svg viewBox="0 0 36 56" preserveAspectRatio="none">
                <path
                  d="M1 0V28H36"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="3"
                  strokeDasharray="6 4"
                />
              </svg>
              <details>
                <summary>{n.name}/</summary>
                {children(n).map((c) => (
                  <code key={c.path}>
                    {c.name}
                    {directory(c) ? "/" : ""}{" "}
                  </code>
                ))}
                {!n.kids.size && "No children returned"}
              </details>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

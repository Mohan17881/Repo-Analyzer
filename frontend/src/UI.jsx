import { useState } from "react";
import { Copy, Check } from "lucide-react";
export function CopyButton({ value, label = "Copy" }) {
  const [status, set] = useState("");
  return (
    <button
      aria-live="polite"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          set("Copied");
        } catch {
          set("Copy failed");
        }
        setTimeout(() => set(""), 1800);
      }}
    >
      {status === "Copied" ? <Check size={16} /> : <Copy size={16} />}
      {status || label}
    </button>
  );
}
export function Logo({ icon, size = 20 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path fill="currentColor" d={icon.path} />
    </svg>
  );
}

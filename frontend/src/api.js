import axios from "axios";
const base = (import.meta.env.VITE_API_URL || "").trim().replace(/\/+$/, "");
export async function analyze(url) {
  if (!base)
    throw Error("Missing VITE_API_URL. Check the frontend environment.");
  let response;
  try {
    response = await axios.post(base + "/analyze", { url }, { timeout: 90000 });
  } catch (e) {
    const { status, data } = e.response || {};
    const detail = data?.detail;
    const delay = detail?.retry_after_seconds ?? data?.retry_after_seconds;
    if (status === 429)
      throw Error(
        "Request limit reached. " +
          (delay
            ? "Try again in " + delay + " seconds."
            : "Please try again later."),
      );
    if (status === 404 || status === 403)
      throw Error("Repository unavailable. Check the URL and public access.");
    if (status === 400 || status === 422)
      throw Error("Check the repository address and try again.");
    throw Error(
      e.code === "ECONNABORTED"
        ? "Analysis timed out. Try again."
        : "Analysis service unavailable. Check your connection and retry.",
    );
  }
  if (!response.data?.repo || !response.data.detected)
    throw Error("Incomplete report. Please retry.");
  return response.data;
}

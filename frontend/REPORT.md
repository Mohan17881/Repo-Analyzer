# Report integration

Run `npm test` in frontend with Chrome installed. The suite builds the production bundle, serves it locally, and intercepts /analyze in Playwright. Python and Go responses are synthetic browser fixtures only. Set SHOTS to an existing directory to capture desktop and mobile PNGs. The default browser channel is chrome.

The explorer merges contents with folder_structure. Only explicit file entries contribute to the confirmed count. Folder connections represent containment. The diagram uses native disclosure controls and page scrolling instead of a zoomable canvas. Manifest names are highlighted. Setup commands are suggestions from run_locally. Their clone placeholders use the canonical GitHub URL and directory name.

## Proposed optional response fields

These fields are proposals only. No backend changes are included.

- summary as a short plain-text string describing purpose and audience
- sections as an array of {id, title, markdown, evidencePaths}
- architecture.nodes as an array of {id, label, description, evidencePaths}
- architecture.edges as an array of {source, target, relationship, inferred, evidencePaths} referencing node IDs
- setup as an array of {scope, workingDirectory, prerequisites, steps}, each step containing {description, command, evidencePath, verified}
- files as paginated typed entries with {path, type, importantReason, html_url}, plus totalFiles and truncated

For real progress, keep synchronous POST /analyze for current clients. An optional asynchronous endpoint could return a job ID and an authorized event stream URL. Emit server-sourced events with jobId, sequence, stage, timestamp and status. Include a result on completion or a safe error message and retry delay on failure. Report percentages only for stages with measurable totals.

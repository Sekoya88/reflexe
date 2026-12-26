// Pi lets an extension change a command, not the variables of its shell: one line goes before each command, as with shellCommandPrefix.
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const quote = (path) => `'${path.replaceAll("'", "'\\''")}'`;
const root = dirname(dirname(fileURLToPath(import.meta.url)));
const load = quote(`${root}/shell/load`);
// For `reflexe canary`. A folder with a colon in its name cannot stand in PATH.
const find = root.includes(":") ? "" : `command -v reflexe >/dev/null || PATH=$PATH:${quote(`${root}/bin`)}; `;
const line = `${find}if [ -r ${load} ]; then . ${load}; fi`;

export default function (pi) {
  if (process.platform === "win32") return;
  pi.on("tool_call", (event) => {
    if (event.toolName !== "bash") return;
    // Another shell, as fish, could not read the line. An error here would block the command, so an older Pi may lack getSettings.
    const shell = pi.getSettings?.()?.shellPath;
    if (shell && !/(^|\/)(ba|z)?sh$/.test(shell)) return;
    event.input.command = `${line}\n${event.input.command}`;
  });
}

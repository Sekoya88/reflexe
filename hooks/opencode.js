// OpenCode asks its plugins for more variables before each command: the two of shell/arm.
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const loaders = { ZDOTDIR: join(root, "shell/zdot"), BASH_ENV: join(root, "shell/env.bash") };

async function shellEnv({ callID }, output) {
  // Without a callID, it is a terminal that the person opens. With REFLEXE_PID, `reflexe run` set the variables before.
  if (!callID || process.env.REFLEXE_PID || !Object.values(loaders).every((path) => existsSync(path))) return;
  const env = { ...process.env, ...output.env };
  for (const [name, path] of Object.entries(loaders)) {
    if (env[name] !== undefined) output.env[`REFLEXE_USER_${name}`] = env[name];
    output.env[name] = path;
  }
  // For `reflexe canary`. A folder with a colon in its name cannot stand in PATH.
  if (!env.PATH || root.includes(":")) return;
  if (!env.PATH.split(":").some((folder) => existsSync(join(folder, "reflexe")))) output.env.PATH = `${env.PATH}:${join(root, "bin")}`;
}

export default { server: async () => ({ "shell.env": shellEnv }) };

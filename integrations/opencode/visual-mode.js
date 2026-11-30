// visual-mode for opencode: hands each batch to the session as a message, the way Claude Code's plugin monitor does.
//
// opencode reads the `visual` skill from ~/.agents/skills or ~/.claude/skills (visual-mode skill install). Without
// this plugin the agent has to keep running `visual-mode watch --once` itself. With it, the agent calls the
// `visual_mode_watch` tool once: the plugin launches the widget, follows `visual-mode watch --follow`, and puts
// every batch (and error) line into that session.
//
// Install: visual-mode skill install opencode   (copies this file to ~/.config/opencode/plugin/visual-mode.js)
// For opencode 1.x (its plugin API); plain JavaScript, no imports beyond node's own.

import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { createInterface } from "node:readline";

function visualModeCommand() {
  for (const dir of (process.env.PATH || "").split(":")) {
    if (dir && existsSync(join(dir, "visual-mode"))) return join(dir, "visual-mode");
  }
  const local = join(homedir(), ".local", "bin", "visual-mode");
  return existsSync(local) ? local : null;
}

export default async function visualModePlugin({ client, directory }) {
  let watcher = null; // { proc, sessionID }

  const stop = () => {
    if (watcher) {
      watcher.proc.kill();
      watcher = null;
    }
  };

  const tell = (sessionID, text) =>
    client.session
      .promptAsync({ path: { id: sessionID }, body: { parts: [{ type: "text", text }] } })
      .catch(() => {}); // the session may be gone: nothing to tell then

  return {
    tool: {
      visual_mode_watch: {
        description:
          "visual-mode (the /visual skill): launch the widget and deliver every batch the user sends to this " +
          "session as a message. Call it once instead of running `visual-mode watch` yourself.",
        args: {},
        async execute(_args, context) {
          const cmd = visualModeCommand();
          if (!cmd) {
            return "visual-mode is not installed: curl -fsSL https://visual-mode.com/install.sh | sh";
          }
          const cwd = context.directory || directory;
          if (watcher && watcher.sessionID === context.sessionID && watcher.proc.exitCode === null) {
            return "Already watching: each batch arrives in this session as a message.";
          }
          stop(); // one watcher, for the session that asked last
          spawn(cmd, ["launch"], { cwd, stdio: "ignore", detached: true }).unref();
          const proc = spawn(cmd, ["watch", "--follow"], { cwd, stdio: ["ignore", "pipe", "ignore"] });
          const sessionID = context.sessionID;
          watcher = { proc, sessionID };
          createInterface({ input: proc.stdout }).on("line", (line) => {
            if (!line.startsWith("VISUAL-MODE ") || line.startsWith("VISUAL-MODE watching")) return;
            tell(
              sessionID,
              `${line}\n\n(visual-mode: handle this as the visual skill says under "On each batch event"; ` +
                "do not start a watch of your own, this plugin keeps watching.)",
            );
          });
          proc.on("exit", () => {
            if (watcher && watcher.proc === proc) watcher = null;
          });
          return (
            "Watching visual-mode: the widget is up, and each batch arrives in this session as a message. " +
            "Tell the user: press Record, talk while pointing, press Implement."
          );
        },
      },
    },
    dispose: async () => stop(),
  };
}

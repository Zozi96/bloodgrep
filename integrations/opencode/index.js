import { spawnSync } from "node:child_process";

const SPOOR_BIN = process.env.SPOOR_BIN || "spoor";
const PRE_TOOL_TIMEOUT_MS = 5000;
const SESSION_TIMEOUT_MS = 10000;

function runHook(event, payload, timeoutMs) {
  try {
    const res = spawnSync(
      SPOOR_BIN,
      ["hook", event, "--agent", "opencode"],
      {
        input: JSON.stringify(payload),
        encoding: "utf8",
        timeout: timeoutMs,
        windowsHide: true,
      },
    );
    if (res.error || res.status !== 0) {
      return null;
    }
    const text = (res.stdout || "").trim();
    if (!text) {
      return null;
    }
    return JSON.parse(text);
  } catch {
    return null;
  }
}

function checkPreTool(tool, args, directory) {
  const name = String(tool || "").toLowerCase();
  if (
    name !== "grep" &&
    name !== "glob" &&
    name !== "bash" &&
    name !== "shell" &&
    name !== "edit" &&
    name !== "multiedit" &&
    name !== "write"
  ) {
    return null;
  }
  const decision = runHook(
    "pre-tool",
    {
      tool: name,
      args: args && typeof args === "object" ? args : {},
      cwd: directory || process.cwd(),
    },
    PRE_TOOL_TIMEOUT_MS,
  );
  if (decision && decision.decision === "deny" && decision.reason) {
    throw new Error(decision.reason);
  }
  return decision;
}

function notifySessionStart(directory, sessionID) {
  const payload = { cwd: directory || process.cwd() };
  if (sessionID) {
    payload.sessionID = sessionID;
  }
  return runHook("session-start", payload, SESSION_TIMEOUT_MS);
}

// OpenCode V1 function plugin export (`plugin: [...]` / `.opencode/plugins/*.js`).
export const SpoorPlugin = async (input) => {
  const directory = input?.directory || process.cwd();
  const seenSessions = new Set();
  return {
    "tool.execute.before": async (toolInput, output) => {
      const toolName = toolInput?.tool;
      const toolArgs = output?.args ?? toolInput?.args ?? {};
      checkPreTool(toolName, toolArgs, toolInput?.directory || directory);
    },
    event: async ({ event }) => {
      if (event?.type === "session.created") {
        const sid = event?.properties?.info?.id || "default";
        if (seenSessions.has(sid)) return;
        seenSessions.add(sid);
        notifySessionStart(directory, event?.properties?.info?.id);
      }
    },
  };
};

// OpenCode V2 descriptor shape with `id` and `setup(ctx)` alongside V1 compatibility.
const plugin = {
  id: "spoor",
  async setup(ctx) {
    const directory = ctx?.location?.directory || process.cwd();
    const startup = notifySessionStart(directory);
    const seenSessions = new Set();

    if (typeof ctx?.hooks?.on === "function") {
      ctx.hooks.on("tool.execute.before", async (event) => {
        const decision = checkPreTool(
          event?.tool,
          event?.args,
          event?.directory || directory,
        );
        if (
          decision?.decision === "allow" &&
          decision?.additionalContext &&
          event?.sessionID &&
          typeof ctx?.session?.instructions?.entry?.put === "function"
        ) {
          try {
            await ctx.session.instructions.entry.put({
              sessionID: event.sessionID,
              key: "spoor-fanout",
              value: decision.additionalContext,
            });
          } catch {
            // Fail open if instructions API is unavailable.
          }
        }
      });
      ctx.hooks.on("session.created", async (event) => {
        const sid = event?.sessionID || event?.properties?.info?.id || "default";
        if (seenSessions.has(sid)) return;
        seenSessions.add(sid);
        const note =
          notifySessionStart(
            event?.directory || directory,
            event?.sessionID || event?.properties?.info?.id,
          ) || startup;
        if (
          note?.additionalContext &&
          event?.sessionID &&
          typeof ctx?.session?.instructions?.entry?.put === "function"
        ) {
          try {
            await ctx.session.instructions.entry.put({
              sessionID: event.sessionID,
              key: "spoor",
              value: note.additionalContext,
            });
          } catch {
            // Fail open if instructions API is unavailable.
          }
        }
      });
    }
  },
};

export default plugin;

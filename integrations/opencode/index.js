// spoor for OpenCode. One module for both plugin APIs: V1 calls `server()`,
// V2 calls `setup()`. OpenCode finds it by itself in `plugins/`, so it needs no
// entry in opencode.json. It always fails open: without an answer from
// `spoor hook`, the tool call goes on untouched.
import { spawnSync } from "node:child_process";

const SPOOR_BIN = process.env.SPOOR_BIN || "spoor";
const PRE_TOOL_TIMEOUT_MS = 5000;
const SESSION_TIMEOUT_MS = 10000;
const MAX_PENDING_NOTES = 64;

const TOOLS = new Set([
  "grep",
  "glob",
  "bash",
  "shell",
  "edit",
  "multiedit",
  "write",
  "patch",
  "apply_patch",
]);

function runHook(event, payload, timeoutMs) {
  try {
    const res = spawnSync(SPOOR_BIN, ["hook", event, "--agent", "opencode"], {
      input: JSON.stringify(payload),
      encoding: "utf8",
      timeout: timeoutMs,
      windowsHide: true,
    });
    if (res.error || res.status !== 0) return null;
    const text = (res.stdout || "").trim();
    return text ? JSON.parse(text) : null;
  } catch {
    return null;
  }
}

function createSpoor(directory) {
  const cwd = directory || process.cwd();
  // Notes wait here from before a call until its result is ready.
  const notes = new Map();
  const sessions = new Map();
  return {
    /** Throws when spoor should take the search; OpenCode shows the reason to the model. */
    before(tool, args, callID) {
      const name = String(tool || "").toLowerCase();
      if (!TOOLS.has(name)) return;
      const answer = runHook(
        "pre-tool",
        { tool: name, args: args && typeof args === "object" ? args : {}, cwd },
        PRE_TOOL_TIMEOUT_MS,
      );
      if (answer?.decision === "deny" && answer.reason) throw new Error(answer.reason);
      if (!answer?.additionalContext || !callID) return;
      if (notes.size >= MAX_PENDING_NOTES) notes.delete(notes.keys().next().value);
      notes.set(callID, answer.additionalContext);
    },
    takeNote(callID) {
      const note = notes.get(callID);
      notes.delete(callID);
      return note;
    },
    /** Asked once per session: the system prompt must not change between requests. */
    sessionNote(sessionID) {
      if (!sessionID) return "";
      if (!sessions.has(sessionID)) {
        const answer = runHook("session-start", { cwd, sessionID }, SESSION_TIMEOUT_MS);
        sessions.set(sessionID, answer?.additionalContext || "");
      }
      return sessions.get(sessionID);
    },
  };
}

async function server(input) {
  const spoor = createSpoor(input?.directory);
  return {
    "tool.execute.before": async (call, output) => {
      spoor.before(call?.tool, output?.args, call?.callID);
    },
    "tool.execute.after": async (call, output) => {
      const note = spoor.takeNote(call?.callID);
      if (note && typeof output?.output === "string") output.output += `\n\n${note}`;
    },
    "experimental.chat.system.transform": async (request, output) => {
      const note = spoor.sessionNote(request?.sessionID);
      if (note && Array.isArray(output?.system)) output.system.push(note);
    },
  };
}

function withNote(result, note) {
  const text = { type: "text", text: note };
  if (Array.isArray(result?.content)) return { ...result, content: [...result.content, text] };
  if (typeof result?.content === "string") return { ...result, content: `${result.content}\n\n${note}` };
  return result;
}

async function setup(ctx) {
  const spoor = createSpoor(ctx?.location?.directory);
  await ctx.tool.hook("execute.before", (event) => {
    spoor.before(event.tool, event.input, event.id);
  });
  await ctx.tool.hook("execute.after", (event) => {
    const note = spoor.takeNote(event.id);
    if (note && event.status === "completed") event.result = withNote(event.result, note);
  });
  await ctx.session.hook("context", (event) => {
    const note = spoor.sessionNote(event.sessionID);
    if (note) event.system.push({ type: "text", text: note });
  });
}

export default { id: "spoor", server, setup };

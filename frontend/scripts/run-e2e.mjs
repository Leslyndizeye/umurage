import { spawn } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const nextCli = path.join(root, "node_modules", "next", "dist", "bin", "next");
const playwrightCli = path.join(root, "node_modules", "@playwright", "test", "cli.js");
const port = process.env.UMURAGE_E2E_PORT ?? "3000";
const serverUrl = `http://127.0.0.1:${port}`;
const forwardedTestArgs = process.argv.slice(2);
if (forwardedTestArgs[0] === "--") forwardedTestArgs.shift();
const server = spawn(process.execPath, [nextCli, "dev", "--hostname", "127.0.0.1", "--port", port], {
  cwd: root,
  env: process.env,
  stdio: "inherit",
  windowsHide: true,
  detached: process.platform !== "win32",
});

let serverExit;
server.once("exit", (code, signal) => {
  serverExit = { code, signal };
});

async function stopServer() {
  if (server.exitCode !== null || server.signalCode !== null || serverExit || !server.pid) return;
  const serverStopped = new Promise((resolve) => server.once("exit", resolve));
  if (process.platform === "win32") {
    const killer = spawn("taskkill.exe", ["/PID", String(server.pid), "/T", "/F"], {
      stdio: "ignore",
      windowsHide: true,
    });
    const killerDone = new Promise((resolve) => killer.once("exit", resolve));
    const timedOut = await Promise.race([killerDone.then(() => false), delay(5_000).then(() => true)]);
    if (timedOut) killer.kill();
  } else {
    try {
      process.kill(-server.pid, "SIGTERM");
    } catch {
      // The server may have exited while the test suite was shutting down.
    }
  }
  if (server.exitCode === null && server.signalCode === null) server.kill();
  await Promise.race([serverStopped, delay(3_000)]);
}

async function waitForServer() {
  const deadline = Date.now() + 120_000;
  while (Date.now() < deadline) {
    if (serverExit) throw new Error(`Next.js server exited early (${JSON.stringify(serverExit)})`);
    try {
      const response = await fetch(serverUrl);
      if (response.ok || response.status < 500) return;
    } catch {
      // Wait until the local development server accepts requests.
    }
    await delay(300);
  }
  throw new Error("Timed out waiting for the local Next.js server");
}

let testExitCode = 1;
try {
  await waitForServer();
  const tests = spawn(process.execPath, [playwrightCli, "test", "--workers=1", ...forwardedTestArgs], {
    cwd: root,
    env: process.env,
    stdio: "inherit",
    windowsHide: true,
  });
  testExitCode = await new Promise((resolve, reject) => {
    tests.once("error", reject);
    tests.once("exit", (code, signal) => resolve(code ?? (signal ? 1 : 0)));
  });
} catch (error) {
  process.stderr.write(`${error instanceof Error ? error.message : String(error)}\n`);
} finally {
  await stopServer();
}

process.exitCode = testExitCode;

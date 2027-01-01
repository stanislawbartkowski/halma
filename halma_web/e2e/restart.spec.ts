import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";
import { type AddressInfo, createServer } from "node:net";
import { expect, test } from "@playwright/test";
import { pieces, playTurn } from "./helpers";

async function freePort(): Promise<number> {
  const server = createServer().listen(0, "127.0.0.1");
  await once(server, "listening");
  const { port } = server.address() as AddressInfo;
  server.close();
  await once(server, "close");
  return port;
}

test("a game goes on after the server was killed and started again", async ({ page }, testInfo) => {
  const port = await freePort();
  const address = `http://127.0.0.1:${port}`;

  async function startServer(): Promise<ChildProcess> {
    // Python itself and not uv, which would be killed without the server it started
    const server = spawn(
      ".venv/bin/python",
      ["-m", "uvicorn", "api:app", "--port", String(port), "--log-level", "error"],
      {
        cwd: "../halma-api",
        stdio: "inherit",
        env: {
          ...process.env,
          HALMA_BOT_PAUSE: "0.05",
          HALMA_DATABASE_URL: `sqlite:///${testInfo.outputPath("halma.db")}`,
        },
      },
    );
    await expect(async () => expect((await fetch(address)).ok).toBe(true)).toPass();
    return server;
  }

  async function kill(server: ChildProcess) {
    if (server.exitCode !== null || server.signalCode !== null) return;
    server.kill("SIGKILL");
    await once(server, "exit");
  }

  let server = await startServer();
  try {
    await page.goto(address);
    await page.getByRole("button", { name: "Start game" }).click();
    await playTurn(page);
    const before = await pieces(page);
    const game = `${address}/api${new URL(page.url()).pathname}`;
    const saved = await (await fetch(game)).json();

    await kill(server);
    await expect(page.getByRole("alert")).toHaveText(/connection was lost/);
    server = await startServer();

    // The open page finds the server by itself
    await expect(page.getByRole("alert")).toBeHidden({ timeout: 15_000 });
    expect(await (await fetch(game)).json()).toEqual(saved);
    expect(await pieces(page)).toEqual(before);
    await playTurn(page);
  } finally {
    await kill(server);
  }
});

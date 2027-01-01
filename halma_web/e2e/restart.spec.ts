import { type ChildProcess, spawn } from "node:child_process";
import { once } from "node:events";
import { expect, test } from "@playwright/test";

test("a game goes on after the server was killed and started again", async ({ page }, testInfo) => {
  const port = 8124 + testInfo.parallelIndex; // tests that run at the same time need their own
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

  /** Make a move, and wait until it is your turn again. Returns the position. */
  async function playTurn() {
    const yourPiece = page.getByRole("button", { name: /^Your piece on/ }).first();
    await expect(yourPiece).toBeVisible(); // Blue may have to move first
    const before = await position();
    await yourPiece.click();
    await page.getByRole("button", { name: /^Move to/ }).first().click();
    await expect.poll(position).not.toEqual(before);
    await expect(page.getByText(/^Last move: Blue/)).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Your move");
    return position();
  }

  const position = () =>
    page
      .locator("[data-piece]")
      .evaluateAll((pieces) => pieces.map((piece) => piece.getAttribute("data-piece")).sort());

  let server = await startServer();
  try {
    await page.goto(address);
    await page.getByRole("button", { name: "Start game" }).click();
    const before = await playTurn();
    const game = `${address}/api${new URL(page.url()).pathname}`;
    const saved = await (await fetch(game)).json();

    await kill(server);
    await expect(page.getByRole("alert")).toHaveText(/connection was lost/);
    server = await startServer();

    // The open page finds the server by itself
    await expect(page.getByRole("alert")).toBeHidden({ timeout: 15_000 });
    expect(await (await fetch(game)).json()).toEqual(saved);
    expect(await position()).toEqual(before);
    expect(await playTurn()).not.toEqual(before);
  } finally {
    await kill(server);
  }
});

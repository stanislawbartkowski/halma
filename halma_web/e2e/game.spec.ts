import { type APIRequestContext, expect, type Page, test } from "@playwright/test";
import type { Game } from "../src/api/client";
import { startingPosition } from "../src/board/start";
import type { Settings } from "../src/game/seats";
import { headline, playTurn } from "./helpers";
import winningGame from "./winning-game.json" with { type: "json" };

const yourPiece = (page: Page) => page.getByRole("button", { name: /^Your piece on/ });

/** A game between two people, in which seat 1 moves first. */
async function gameForTwo(request: APIRequestContext) {
  for (;;) {
    const { id } = await (await request.post("/api/games", { data: { size: 8 } })).json();
    const tokens: string[] = [];
    for (const name of ["Red", "Blue"]) {
      const joined = await request.post(`/api/games/${id}/players`, { data: { name } });
      tokens.push((await joined.json()).token);
    }
    const game: Game = await (await request.get(`/api/games/${id}`)).json();
    if (game.to_move === 1) return { id, tokens };
  }
}

test("a whole game, up to the win", async ({ page, request }) => {
  const { id, tokens } = await gameForTwo(request);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.addInitScript(
    ([key, seat]) => localStorage.setItem(key!, seat!),
    [`halma:seat:${id}`, JSON.stringify({ seat: 1, token: tokens[0] })],
  );
  await page.goto(`/games/${id}`);

  for (const [index, move] of winningGame.entries()) {
    const [from, to] = move.split(" ");
    if (index % 2 === 0) {
      await page.getByRole("button", { name: `Your piece on ${from}`, exact: true }).click();
      await page.getByRole("button", { name: `Move to ${to}`, exact: true }).click();
      await expect(headline(page)).not.toHaveText("Your move");
    } else {
      const played = await request.post(`/api/games/${id}/moves`, {
        data: { turn: index + 1, from, to },
        headers: { Authorization: `Bearer ${tokens[1]}` },
      });
      expect(played.status()).toBe(201);
    }
  }
  await expect(headline(page)).toHaveText("You win");
  await expect(page.getByText("10 of 10 in camp")).toBeVisible();

  await page.getByRole("link", { name: "Replay" }).click();
  await expect(headline(page)).toHaveText("The start");
  await page.getByRole("button", { name: "End" }).click();
  await expect(headline(page)).toHaveText(`Move ${winningGame.length} of ${winningGame.length}`);
  await expect(page.getByText(/You win/)).toBeVisible();
  await expect(page.getByText("10 of 10 in camp")).toBeVisible();
});

test("against an automated player: move, reload, resign and start again", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("radio", { name: "10 × 10" }).check();
  await page.getByRole("radio", { name: "Top right" }).check();
  await page.getByRole("button", { name: "Start game" }).click();

  await playTurn(page);
  await expect(page.getByText(/^Last move: Red/)).toBeVisible();

  await page.reload();
  await expect(yourPiece(page).first()).toBeVisible();

  await page.getByRole("button", { name: "Resign" }).click();
  await page.getByRole("button", { name: "Keep playing" }).click();
  await page.getByRole("button", { name: "Resign" }).click();
  await page.getByRole("button", { name: "Resign" }).click();
  await expect(headline(page)).toHaveText("You resigned");

  await page.getByRole("link", { name: "New game" }).click();
  await expect(page.getByRole("radio", { name: "10 × 10" })).toBeChecked();
  await expect(page.getByRole("radio", { name: "Top right" })).toBeChecked();
});

test("three players, from the top left corner", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("radio", { name: "2", exact: true }).check();
  await expect(page.getByRole("radio", { name: "16 × 16" })).toBeChecked();
  await expect(page.getByRole("radio", { name: "8 × 8" })).toBeDisabled();
  await page.getByRole("radio", { name: "Top left" }).check();
  await page.getByRole("button", { name: "Start game" }).click();

  const names = page.getByRole("listitem");
  await expect(names).toHaveText([/Empty corner/, /You/, /Yellow/, /Black/]);
  for (let turn = 0; turn < 2; turn++) {
    await playTurn(page);
    await expect(page.getByText(/^Last move: Black/)).toBeVisible();
  }
});

test("a move with the keyboard, shown as an animation", async ({ page, request }) => {
  const { id, tokens } = await gameForTwo(request);
  await page.addInitScript(
    ([key, seat]) => localStorage.setItem(key!, seat!),
    [`halma:seat:${id}`, JSON.stringify({ seat: 1, token: tokens[0] })],
  );
  await page.goto(`/games/${id}`);
  await page.getByRole("button", { name: "Your piece on a2" }).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Move to c4" }).focus();
  const animated = page.waitForFunction(() =>
    document
      .getAnimations()
      .some(({ effect }) => (effect as KeyframeEffect).target?.querySelector("[data-piece='1-c4']")),
  );
  await page.keyboard.press("Space");
  await animated;
  await expect(page.locator("[data-piece='1-c4']")).toBeVisible();
  await expect(page.locator("[data-square='c4']")).toBeFocused();
});

test("a game that the server does not know", async ({ page }) => {
  await page.goto("/games/missing");
  await expect(headline(page)).toHaveText("Game not found");
});

test("the largest board fits on a phone", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto("/");
  await page.getByRole("radio", { name: "3", exact: true }).check();
  const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  expect(await overflow()).toBe(0);
  await page.getByRole("button", { name: "Start game" }).click();
  await yourPiece(page).first().click();
  expect(await overflow()).toBe(0);
});

test("the board on the setup page matches the game on the server", async ({ request }) => {
  const settings: Settings[] = [
    { opponents: 1, size: 8, seat: 1 },
    { opponents: 1, size: 10, seat: 1 },
    { opponents: 1, size: 16, seat: 1 },
    { opponents: 3, size: 16, seat: 1 },
  ];
  for (const chosen of settings) {
    const data = { size: chosen.size, players: chosen.opponents === 1 ? 2 : 4 };
    const game: Game = await (await request.post("/api/games", { data })).json();
    const camps = (players: Pick<Game["players"][number], "seat" | "home" | "target" | "pieces">[]) =>
      players.map(({ seat, home, target, pieces }) => ({
        seat,
        home: home.toSorted(),
        target: target.toSorted(),
        pieces: pieces.toSorted(),
      }));
    expect(camps(startingPosition(chosen))).toEqual(camps(game.players));
  }
});

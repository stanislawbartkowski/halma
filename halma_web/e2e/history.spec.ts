import { expect, type Page, test } from "@playwright/test";
import { headline, pieces, playTurn } from "./helpers";

const control = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

test("your games, and a replay of one of them", async ({ page }) => {
  await page.goto("/history");
  await page.getByRole("main").getByRole("link", { name: "Log in" }).click();
  await page.getByRole("main").getByRole("link", { name: "Create account" }).click();
  await expect(headline(page)).toHaveText("Create account"); // not the name field of the login
  await page.getByLabel("Name").fill(`Ann ${crypto.randomUUID().slice(0, 8)}`);
  await page.getByLabel("Password").fill("correct horse");
  await control(page, "Create account").click();
  await expect(headline(page)).toHaveText("Your games"); // back where the login was needed
  await page.getByRole("link", { name: "New game" }).click();

  // Three players, so the replay starts with an empty corner
  await page.getByRole("radio", { name: "2", exact: true }).check();
  const start = await pieces(page);
  expect(start).toHaveLength(39);
  await control(page, "Start game").click();
  await playTurn(page);

  // Leave while the others move: the list follows the game
  await page.getByRole("button", { name: /^Your piece on/ }).first().click();
  await page.getByRole("button", { name: /^Move to/ }).first().click();
  await expect(headline(page)).not.toHaveText("Your move");
  await page.getByRole("link", { name: "Your games" }).click();
  const card = page.getByRole("listitem");
  await expect(card).toHaveCount(1);
  await expect(card).toContainText("Your move");
  await expect(card).toContainText("against Blue and Yellow");
  await card.getByRole("link").click();

  await control(page, "Resign").click();
  await control(page, "Resign").click();
  await expect(headline(page)).toHaveText("You resigned");
  const end = await pieces(page);
  await page.getByRole("link", { name: "Replay" }).click();

  await expect(headline(page)).toHaveText("The start");
  expect(await pieces(page)).toEqual(start);
  await expect(control(page, "Back")).toBeDisabled();
  await control(page, "Forward").click();
  await expect(headline(page)).toHaveText(/^Move 1 of \d+$/);
  await page.keyboard.press("ArrowLeft");
  await expect(headline(page)).toHaveText("The start");

  await control(page, "End").click();
  await expect(headline(page)).toHaveText("You resigned");
  expect(await pieces(page)).toEqual(end);
  await expect(control(page, "Forward")).toBeDisabled();

  await control(page, "Play").click(); // starts again from the end
  await expect(headline(page)).toHaveText(/^Move 2 of/);
  await control(page, "Pause").click();
  await page.getByRole("slider").fill("1");
  await expect(headline(page)).toHaveText(/^Move 1 of/);

  await page.getByRole("link", { name: "Back to the game" }).click();
  await expect(headline(page)).toHaveText("You resigned");
});

test("a replay of a game that the server does not know", async ({ page }) => {
  await page.goto("/games/missing/replay");
  await expect(headline(page)).toHaveText("Game not found");
});

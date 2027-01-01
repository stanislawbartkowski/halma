import { type Browser, expect, type Page, test } from "@playwright/test";
import { choose, headline } from "./helpers";

const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });
const row = (page: Page, name: string) => page.getByRole("row").filter({ hasText: name });

/** A browser in which a new account is logged in. */
async function newPlayer(browser: Browser, name: string) {
  const player = `${name} ${crypto.randomUUID().slice(0, 8)}`;
  const page = await (await browser.newContext()).newPage();
  const data = { name: player, password: "correct horse" };
  expect((await page.request.post("/api/accounts", { data })).status()).toBe(201);
  await page.goto("/");
  return { page, player };
}

async function resign(page: Page) {
  await button(page, "Resign").click();
  await button(page, "Resign").click();
  await expect(headline(page)).toHaveText("You resigned");
}

test("a game between two accounts changes their ratings", async ({ browser }) => {
  const [ann, bob] = [await newPlayer(browser, "Ann"), await newPlayer(browser, "Bob")];
  await choose(ann.page, "Friends to invite", "1");
  await button(ann.page, "Create game").click();
  await expect(headline(ann.page)).toHaveText("Waiting for players");
  await bob.page.goto(ann.page.url());
  await button(bob.page, "Play as Blue").click();
  await resign(bob.page);

  await expect(ann.page.getByText("Your rating went from 1000 to 1016.")).toBeVisible();
  await expect(bob.page.getByText("Your rating went from 1000 to 984.")).toBeVisible();

  await ann.page.getByRole("link", { name: "Your games" }).click();
  await expect(ann.page.getByText("Your rating is 1016, with 1 won and 0 lost.")).toBeVisible();
  await ann.page.getByRole("link", { name: "All scores" }).click();
  await expect(headline(ann.page)).toHaveText("Scores");
  const cells = (page: Page, name: string) => row(page, name).getByRole("cell");
  await expect(cells(ann.page, ann.player)).toHaveText([/^\d+$/, "1016", "1", "0"]);
  await expect(cells(ann.page, bob.player)).toHaveText([/^\d+$/, "984", "0", "1"]);
  await expect(row(ann.page, ann.player)).toHaveAttribute("aria-current", "true");
});

test("a game against an automated player does not count", async ({ browser }) => {
  const { page, player } = await newPlayer(browser, "Cid");
  await button(page, "Start game").click();
  await resign(page);
  await page.getByRole("link", { name: "Scores" }).click();
  await expect(headline(page)).toHaveText("Scores");
  await expect(page.getByText(/^A game counts when/)).toBeVisible();
  await expect(row(page, player)).toHaveCount(0);
  await page.getByRole("link", { name: "Your games" }).click();
  await expect(page.getByRole("listitem")).toHaveCount(1);
  await expect(page.getByText(/^Your rating/)).toHaveCount(0);
});

test("the scores without an account", async ({ page }) => {
  await page.goto("/scores");
  await expect(headline(page)).toHaveText("Scores");
  await expect(page.getByText(/^A game counts when/)).toBeVisible();
});

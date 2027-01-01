import { type Browser, expect, type Page, test } from "@playwright/test";
import { choose, headline, pieces } from "./helpers";

const players = (page: Page) => page.getByRole("listitem");
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true });

/** Create a game and return the link to it. */
async function invite(page: Page, opponents: string, friends: string) {
  await page.goto("/");
  await choose(page, "Opponents", opponents);
  await choose(page, "Friends to invite", friends);
  await button(page, "Create game").click();
  await expect(headline(page)).toHaveText("Waiting for players");
  return page.getByLabel("Link to this game").inputValue();
}

async function openElsewhere(browser: Browser, link: string) {
  const page = await (await browser.newContext()).newPage();
  await page.goto(link);
  return page;
}

test("a friend joins by link, and you play each other", async ({ page, context, browser }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await invite(page, "1", "1");
  await button(page, "Copy link").click();
  await expect(page.getByText(/^Copied/)).toBeVisible();
  const link = await page.evaluate(() => navigator.clipboard.readText());
  expect(link).toBe(page.url());

  const friend = await openElsewhere(browser, link);
  await expect(headline(friend)).toHaveText("Join the game");
  await button(friend, "Play as Blue").click();
  await expect(players(friend)).toHaveText([/Red/, /You/]);
  await expect(players(page)).toHaveText([/You/, /Blue/]);

  for (let turn = 0; turn < 4; turn++) {
    const mover = await Promise.any(
      [page, friend].map(async (one) => {
        await one.getByRole("heading", { name: "Your move" }).waitFor();
        return one;
      }),
    );
    const other = mover === page ? friend : page;
    const before = await pieces(other);
    await mover.getByRole("button", { name: /^Your piece on/ }).first().click();
    await mover.getByRole("button", { name: /^Move to/ }).first().click();
    await expect.poll(() => pieces(other)).not.toEqual(before);
    await expect(headline(other)).toHaveText("Your move");
    await expect(headline(mover)).toHaveText(mover === page ? "Blue to move" : "Red to move");
  }

  // The seat stays with the friend's browser
  await friend.reload();
  await button(friend, "Resign").click();
  await button(friend, "Resign").click();
  await expect(headline(friend)).toHaveText("You resigned");
  await expect(headline(page)).toHaveText("You win");
  await expect(page.getByText("Nobody else is left after 4 moves.")).toBeVisible();

  await page.getByRole("link", { name: "New game" }).click();
  await expect(button(page, "Create game")).toBeVisible();
});

test("a friend with an account, an automated player and an empty corner", async ({ page, browser }) => {
  const link = await invite(page, "2", "1");
  await expect(players(page)).toHaveText([/You/, "Open seat", /Yellow/, /Empty corner/]);

  const friend = await openElsewhere(browser, link);
  await friend.getByRole("main").getByRole("link", { name: "log in" }).click();
  await friend.getByRole("main").getByRole("link", { name: "Create account" }).click();
  await expect(headline(friend)).toHaveText("Create account");
  const name = `Bob ${crypto.randomUUID().slice(0, 8)}`;
  await friend.getByLabel("Name").fill(name);
  await friend.getByLabel("Password").fill("correct horse");
  await button(friend, "Create account").click();

  await button(friend, "Play as Blue").click();
  await expect(players(friend)).toHaveText([/Red/, /You/, /Yellow/, /Empty corner/]);
  await expect(players(page)).toHaveText([/You/, new RegExp(name), /Yellow/, /Empty corner/]);

  await friend.getByRole("link", { name: "Your games" }).click();
  await expect(players(friend)).toContainText(["against Red and Yellow"]);
});

test("changing seats, and the computer for a friend who does not come", async ({ page, browser }) => {
  const friend = await openElsewhere(browser, await invite(page, "3", "3"));
  await button(friend, "Play as Blue").click();
  await expect(players(page)).toHaveText([/You/, /Blue/, "Open seat", "Open seat"]);
  await button(friend, "Leave").click();
  await expect(players(page)).toHaveText([/You/, "Open seat", "Open seat", "Open seat"]);
  await button(friend, "Play as Black").click();
  await expect(players(friend)).toHaveText([/Red/, "Open seat", "Open seat", /You/]);

  await button(page, "Let the computer play Blue").click();
  await button(page, "Let the computer play Yellow").click();
  for (const one of [page, friend]) await expect(button(one, "Resign")).toBeVisible();

  const late = await openElsewhere(browser, page.url());
  await expect(players(late)).toHaveCount(4);
  await expect(late.getByRole("button", { name: /^Play as/ })).toHaveCount(0);
});

test("a seat that someone else has just taken", async ({ page, browser }) => {
  const link = await invite(page, "2", "2");
  const friend = await openElsewhere(browser, link);
  await expect(button(friend, "Play as Blue")).toBeVisible();
  // Answer as the server does when another friend is faster
  const taken = { code: "seat_taken", detail: "Someone else has just taken this seat" };
  await friend.route("**/players", (route) => route.fulfill({ status: 409, json: taken }));
  await button(friend, "Play as Blue").click();
  await expect(friend.getByRole("alert")).toHaveText(taken.detail);
  await friend.unroute("**/players");
  await button(friend, "Play as Yellow").click();
  await expect(players(friend)).toHaveText([/Red/, "Open seat", /You/, /Empty corner/]);
});

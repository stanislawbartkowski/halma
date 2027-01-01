import { expect, type Page } from "@playwright/test";

export const headline = (page: Page) => page.getByRole("heading", { level: 1 });

/** Answer a question on the setup page, such as how many opponents you want. */
export const choose = (page: Page, question: string, answer: string) =>
  page
    .getByRole("group", { name: question })
    .getByRole("radio", { name: answer, exact: true })
    .check();

/** Where every piece is, such as "1-a4" for a piece of seat 1. */
export const pieces = (page: Page) =>
  page
    .locator("[data-piece]")
    .evaluateAll((all) => all.map((piece) => piece.getAttribute("data-piece")).sort());

/** Make a move, and wait until the automated players have answered it. */
export async function playTurn(page: Page) {
  const yourPiece = page.getByRole("button", { name: /^Your piece on/ }).first();
  await expect(yourPiece).toBeVisible(); // others may have to move first
  const before = await pieces(page);
  await yourPiece.click();
  await page.getByRole("button", { name: /^Move to/ }).first().click();
  // Until the move arrives, the page still says that it is your turn
  await expect.poll(() => pieces(page)).not.toEqual(before);
  await expect(headline(page)).toHaveText("Your move");
}

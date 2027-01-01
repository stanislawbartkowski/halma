import { expect, test } from "@playwright/test";
import { choose, headline, playTurn } from "./helpers";

test("choosing how the computer plays", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText(/whatever the others do/)).toBeVisible();
  await choose(page, "How the computer plays", "Rival");
  await expect(page.getByText(/how the others will reply/)).toBeVisible();
  await choose(page, "Level", "Hard");
  await page.getByRole("button", { name: "Start game" }).click();
  await expect(page.getByRole("listitem")).toHaveText([/^You0 of/, /^Blue Rival, hard0 of/]);
  await playTurn(page);

  await page.getByRole("button", { name: "Resign" }).click();
  await page.getByRole("button", { name: "Resign" }).click();
  await expect(headline(page)).toHaveText("You resigned");
  await page.getByRole("link", { name: "New game" }).click();
  await expect(page.getByRole("radio", { name: "Rival" })).toBeChecked();
  await expect(page.getByRole("radio", { name: "Hard" })).toBeChecked();

  // Nothing to choose if all opponents are friends
  await choose(page, "Friends to invite", "1");
  await expect(page.getByRole("group", { name: "Level" })).toHaveCount(0);
});

test("the computer plays the same way for a friend who does not come", async ({ page }) => {
  await page.goto("/");
  await choose(page, "Opponents", "3");
  await choose(page, "Friends to invite", "1");
  await choose(page, "Level", "Easy");
  await page.getByRole("button", { name: "Create game" }).click();
  await page.getByRole("button", { name: "Let the computer play Blue" }).click();
  await expect(page.getByText("Race, easy")).toHaveCount(3);
});

import { expect, type Page, test } from "@playwright/test";
import { headline } from "./helpers";

const PASSWORD = "correct horse";
const account = (page: Page) => page.getByRole("navigation", { name: "Account" });

/** A name that no other test has taken, also when tests are repeated. */
const newName = () => `Ann ${crypto.randomUUID().slice(0, 8)}`;

async function fillIn(page: Page, button: "Log in" | "Create account", name: string, password = PASSWORD) {
  await expect(headline(page)).toHaveText(button); // not the fields of the other form
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: button }).click();
}

test("a game of an account goes on in another browser", async ({ page, browser }) => {
  const name = newName();
  await page.goto("/");
  await account(page).getByRole("link", { name: "Create account" }).click();
  await fillIn(page, "Create account", name);
  await expect(account(page)).toContainText(name);

  // With an empty corner, which must not take the seat of the account
  await page.getByRole("radio", { name: "2", exact: true }).check();
  await page.getByRole("button", { name: "Start game" }).click();
  await expect(page.getByRole("listitem")).toHaveText([/You/, /Blue/, /Yellow/, /Empty corner/]);
  await expect(headline(page)).toHaveText("Your move");

  const elsewhere = await (await browser.newContext()).newPage();
  await elsewhere.goto(page.url());
  await expect(headline(elsewhere)).toHaveText(`${name} to move`);
  await account(elsewhere).getByRole("link", { name: "Log in" }).click();
  await fillIn(elsewhere, "Log in", name, "wrong horse");
  await expect(elsewhere.getByRole("alert")).toHaveText("The name or the password is wrong");
  await fillIn(elsewhere, "Log in", name);

  // Back in the game, now as a player
  await expect(headline(elsewhere)).toHaveText("Your move");
  await elsewhere.getByRole("button", { name: /^Your piece on/ }).first().click();
  await elsewhere.getByRole("button", { name: /^Move to/ }).first().click();
  await expect(page.getByText(/^Last move/)).toBeVisible();

  // Logging out leaves nothing behind in this browser
  await account(elsewhere).getByRole("button", { name: "Log out" }).click();
  await expect(account(elsewhere).getByRole("link", { name: "Log in" })).toBeVisible();
  await expect(elsewhere.getByRole("button", { name: "Resign" })).toBeHidden();
  await elsewhere.reload();
  await expect(elsewhere.getByRole("list")).toContainText(name);
  await expect(elsewhere.getByRole("button", { name: "Resign" })).toBeHidden();
});

test("a name that is taken", async ({ page, request }) => {
  const name = newName();
  await request.post("/api/accounts", { data: { name, password: PASSWORD } });
  await page.goto("/login");
  await page.getByRole("link", { name: "Create account" }).last().click();
  await fillIn(page, "Create account", name.toUpperCase());
  await expect(page.getByRole("alert")).toContainText("is taken");
  await expect(account(page).getByRole("link", { name: "Log in" })).toBeVisible();
});

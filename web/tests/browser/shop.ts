import { expect, type Page } from "@playwright/test";

/** Opens a new demo shop and starts a chat as the named customer. Returns the chat's id. */
export async function openChat(page: Page, customer: string): Promise<string> {
  await page.goto("/");
  await page.getByRole("button", { name: "Open a demo shop" }).click();
  await page.getByRole("button", { name: customer }).click();
  await page.waitForURL("**/chat/*");
  return new URL(page.url()).pathname.split("/").at(-1) ?? "";
}

export async function write(page: Page, words: string, label = "Your message") {
  await page.getByLabel(label).fill(words);
  await page.getByRole("button", { name: "Send" }).click();
  // An empty field means that the server has the message.
  await expect(page.getByLabel(label)).toHaveValue("");
}

export const messages = (page: Page) => page.getByRole("log").getByRole("listitem");

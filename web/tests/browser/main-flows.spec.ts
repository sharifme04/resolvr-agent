import { expect, test } from "@playwright/test";
import { messages, openChat, write } from "./shop";

test("a large refund waits for staff, and the customer sees it being paid", async ({
  page,
  context,
}) => {
  await openChat(page, "Tanvir Hasan");
  await write(page, "My watch is broken");
  await expect(messages(page).last()).toContainText(
    "A colleague will check your refund.",
  );
  await expect(page.getByText("Waiting for staff")).toBeVisible();

  const staff = await context.newPage();
  await staff.goto("/staff/approvals");
  await expect(staff.getByText("The screen is dead.")).toBeVisible();
  await staff.getByRole("button", { name: "Approve" }).click();
  await expect(staff.getByText("Nothing waits for a decision.")).toBeVisible();

  // The customer's page was never reloaded.
  await expect(messages(page).last()).toContainText("has been paid");
  await expect(page.getByText("Paid", { exact: true })).toBeVisible();
});

test("a person takes over, answers and gives the chat back", async ({
  page,
  context,
}) => {
  await openChat(page, "Nadia Rahman");
  await write(page, "I want a person");
  await expect(messages(page).last()).toContainText("কর্মী দায়িত্ব নিচ্ছেন");

  const staff = await context.newPage();
  await staff.goto("/staff");
  await expect(staff.getByText("Needs a person")).toBeVisible();
  await staff.getByRole("link", { name: "Nadia Rahman" }).click();
  await expect(staff.getByText("The customer asked for a person.").first()).toBeVisible();
  await write(staff, "Hello, I am Rafi.", "Answer to the customer");
  await expect(messages(page).last()).toContainText("Hello, I am Rafi.");

  await staff.getByRole("button", { name: "Give back" }).click();
  await expect(staff.getByText("Take the conversation over to answer.")).toBeVisible();
  await write(page, "Thanks");
  await expect(messages(page).last()).toContainText("You asked: Thanks");
});

test("a message that could not be sent stays in the field", async ({ page }) => {
  await openChat(page, "Tanvir Hasan");
  await page.route("**/messages", (route) => route.abort());
  await page.getByLabel("Your message").fill("Do not lose this");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toBeVisible();
  await expect(page.getByLabel("Your message")).toHaveValue("Do not lose this");
  await page.unroute("**/messages");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(messages(page).first()).toContainText("Do not lose this");
});

test("another visitor cannot open the chat", async ({ page, browser }) => {
  const id = await openChat(page, "Tanvir Hasan");
  const stranger = await browser.newPage();
  await openChat(stranger, "Tanvir Hasan");
  await stranger.goto(`/chat/${id}`);
  await expect(stranger.getByText("does not exist in your shop")).toBeVisible();
});

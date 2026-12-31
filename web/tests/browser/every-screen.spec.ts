import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import { messages, openChat, write } from "./shop";

const PHONE = { width: 360, height: 740 };
const DESKTOP = { width: 1440, height: 900 };
const LOOKS = [
  { language: "en", theme: "light", size: DESKTOP },
  { language: "de", theme: "dark", size: PHONE },
  { language: "bn", theme: "light", size: PHONE },
  { language: "bn", theme: "dark", size: DESKTOP },
];

for (const { language, theme, size } of LOOKS) {
  test(`screens fit and are accessible: ${language}, ${theme}, ${size.width}px`, async ({
    page,
    context,
    baseURL,
  }, testInfo) => {
    // Six screens, each with a full accessibility check.
    test.slow();
    // The security policy reports a blocked script or style here.
    const errors: string[] = [];
    page.on("console", (entry) => {
      if (entry.type() === "error") errors.push(entry.text());
    });
    await page.setViewportSize(size);
    const id = await openChat(page, "Tanvir Hasan");
    await write(page, "My watch is broken");
    await expect(messages(page)).toHaveCount(2);
    await context.addCookies(
      Object.entries({ locale: language, theme }).map(([name, value]) => ({
        name,
        value,
        url: baseURL,
      })),
    );
    const paths = ["/", `/chat/${id}`, "/staff", `/staff/${id}`];
    for (const path of [...paths, "/staff/approvals", "/staff/numbers"]) {
      await page.goto(path);
      await expect(page.locator("html")).toHaveAttribute("lang", language);
      await expect(page.locator("main")).toBeVisible();
      await expect(page.getByText(/^(Loading|Wird geladen|লোড হচ্ছে)/)).toHaveCount(0);
      await checkScreen(page);
      const name = `${language}-${theme}-${size.width}${path.replaceAll("/", "_").replace(id, "id")}`;
      await page.screenshot({ path: testInfo.outputPath(`${name}.png`), fullPage: true });
    }
    // Before a shop is open, the start page is told so with a 401.
    expect(errors.filter((words) => !words.includes("401"))).toEqual([]);
  });
}

async function checkScreen(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, `${page.url()} is wider than the screen`).toBeLessThanOrEqual(0);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map(({ id, nodes }) => [id, nodes[0]?.html])).toEqual([]);
}

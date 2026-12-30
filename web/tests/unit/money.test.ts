import { expect, it } from "vitest";
import { withoutSourceMarks } from "@/features/chat/live-answer-line";
import { formatMoney } from "@/lib/format/money";

it("shows amounts in the reader's own way", () => {
  expect(formatMoney(890_050, "BDT", "en")).toBe("৳8,900.50");
  expect(formatMoney(890_050, "BDT", "de")).toMatch(/^8\.900,50\s৳$/);
  expect(formatMoney(890_050, "BDT", "bn")).toContain("৮,৯০০.৫০");
});

it("hides source marks while they are being written, and keeps other brackets", () => {
  expect(withoutSourceMarks("In 14 days [refunds/time-limit].")).toBe("In 14 days.");
  expect(withoutSourceMarks("In 14 days [refunds/ti")).toBe("In 14 days");
  expect(withoutSourceMarks("Size [XL] fits")).toBe("Size [XL] fits");
});

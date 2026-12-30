import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SelectField } from "@/components/ui/select-field";

afterEach(cleanup);

it("is found by its label and reports the selected value", () => {
  const onSelect = vi.fn(async () => {});
  const options = [
    { value: "light", label: "Light" },
    { value: "dark", label: "Dark" },
  ];
  render(
    <SelectField label="Theme" value="light" options={options} onSelect={onSelect} />,
  );
  fireEvent.change(screen.getByLabelText("Theme"), { target: { value: "dark" } });
  expect(onSelect).toHaveBeenCalledWith("dark");
});

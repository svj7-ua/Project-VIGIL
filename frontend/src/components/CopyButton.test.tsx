import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../i18n";
import { renderWithProviders } from "../test-utils";
import { CopyButton } from "./CopyButton";

beforeEach(async () => {
  await setLocale("en");
});
afterEach(() => vi.restoreAllMocks());

describe("CopyButton", () => {
  it("copies the text and confirms", async () => {
    const user = userEvent.setup(); // installs its own clipboard stub: override it afterwards
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    renderWithProviders(<CopyButton text="nmap -sV 10.0.0.5" />);
    await user.click(screen.getByRole("button", { name: "Copy" }));
    expect(writeText).toHaveBeenCalledWith("nmap -sV 10.0.0.5");
    expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("reports a failure instead of pretending it worked", async () => {
    const user = userEvent.setup();
    Object.defineProperty(navigator, "clipboard", { value: { writeText: vi.fn().mockRejectedValue(new Error("denied")) }, configurable: true });
    document.execCommand = vi.fn().mockReturnValue(false);
    renderWithProviders(<CopyButton text="x" />);
    await user.click(screen.getByRole("button", { name: "Copy" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Could not copy" })).toBeInTheDocument());
  });
});

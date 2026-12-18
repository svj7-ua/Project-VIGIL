import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ActiveProjectProvider } from "../../features/projects/ActiveProject";
import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { HelpButton } from "./HelpButton";
import { HelpDrawer } from "./HelpDrawer";
import { HelpProvider } from "./HelpContext";

function Screen() {
  return (
    <ActiveProjectProvider>
    <HelpProvider>
      <p>work area</p>
      <HelpButton subject="SMB" target={{ kind: "context", subject: "SMB", info: { service: "microsoft-ds", port: 445 } }} />
      <HelpDrawer />
    </HelpProvider>
    </ActiveProjectProvider>
  );
}

beforeEach(async () => {
  await setLocale("en");
});
afterEach(() => vi.unstubAllGlobals());

describe("contextual help", () => {
  it("stays hidden until the help button is pressed, and makes no help-related request", async () => {
    const { calls } = mockApi({ "GET /api/projects": { body: [] } });
    renderWithProviders(<Screen />);
    expect(screen.queryByRole("complementary")).toBeNull();
    expect(screen.getByRole("button", { name: "Help: SMB" })).toBeInTheDocument();
    expect(calls.map((c) => c.key)).toEqual(["GET /api/projects"]); // only the project list, nothing for help
  });

  it("suggests tools for the context, opens a tool with the seven-part command help, goes back and closes", async () => {
    mockApi({ "GET /api/projects": { body: [] } });
    const user = userEvent.setup();
    renderWithProviders(<Screen />);

    await user.click(screen.getByRole("button", { name: "Help: SMB" }));
    const panel = await screen.findByRole("complementary", { name: "Contextual help" });
    expect(panel).toHaveTextContent("smbclient");
    expect(panel).toHaveTextContent("enum4linux-ng");

    await user.click(screen.getByRole("button", { name: /smbclient/ }));
    expect(screen.getByRole("heading", { name: "smbclient" })).toBeInTheDocument();
    // the first command, expanded: every part of the structure is there
    const details = screen.getAllByText("List shares anonymously")[0].closest("details")!;
    details.open = true;
    for (const part of ["Purpose", "Syntax", "Parameters", "Expected output", "Interpretation", "Next steps", "References"]) {
      expect(panel).toHaveTextContent(part);
    }
    expect(panel).toHaveTextContent("smbclient -N -L //<TARGET>");

    await user.click(screen.getByRole("button", { name: "← Back" }));
    expect(panel).toHaveTextContent("Tools that may help");

    await user.click(screen.getByRole("button", { name: "Close help" }));
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("closes with Escape when focus is inside the panel", async () => {
    mockApi({ "GET /api/projects": { body: [] } });
    const user = userEvent.setup();
    renderWithProviders(<Screen />);
    await user.click(screen.getByRole("button", { name: "Help: SMB" }));
    await screen.findByRole("complementary");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("says so when there is nothing to suggest", async () => {
    mockApi({ "GET /api/projects": { body: [] } });
    const user = userEvent.setup();
    renderWithProviders(
      <ActiveProjectProvider>
        <HelpProvider>
          <HelpButton subject="x" target={{ kind: "context", subject: "x", info: {} }} />
          <HelpDrawer />
        </HelpProvider>
      </ActiveProjectProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Help: x" }));
    expect(await screen.findByText(/No specific suggestions/)).toBeInTheDocument();
  });
});

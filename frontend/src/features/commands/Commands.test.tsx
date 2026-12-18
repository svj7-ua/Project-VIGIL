import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { CommandCard } from "./CommandCard";

const CMD = {
  id: "c1",
  project_id: "p1",
  name: "SMB shares",
  description: "List shares",
  tool: "smbclient",
  syntax: "smbclient -N -L //<TARGET> -p <PORT>",
  parameters: [
    { name: "TARGET", description: "IP", default: "" },
    { name: "PORT", description: "", default: "445" },
  ],
  expected_output: "A share list",
  category: "enumeration",
  tags: ["smb"],
  created_at: "2026-03-02T10:00:00Z",
  updated_at: "2026-03-02T10:00:00Z",
};

beforeEach(async () => {
  await setLocale("en");
});
afterEach(() => vi.unstubAllGlobals());

describe("CommandCard", () => {
  it("fills placeholders from the context and from defaults, leaving unknown ones visible", async () => {
    mockApi({});
    renderWithProviders(<CommandCard projectId="p1" command={CMD} canEdit context={{ TARGET: "10.0.0.5" }} />);
    expect(screen.getByText("smbclient -N -L //10.0.0.5 -p 445")).toBeInTheDocument();
  });

  it("recomputes the command as the user fills a parameter", async () => {
    mockApi({});
    renderWithProviders(<CommandCard projectId="p1" command={CMD} canEdit />);
    const user = userEvent.setup();
    expect(screen.getByText("smbclient -N -L //<TARGET> -p 445")).toBeInTheDocument();
    await user.click(screen.getByText("Fill in the parameters"));
    await user.type(screen.getByLabelText("TARGET"), "10.9.9.9");
    expect(screen.getByText("smbclient -N -L //10.9.9.9 -p 445")).toBeInTheDocument();
  });

  it("never offers to run it, and read-only users cannot edit", async () => {
    mockApi({});
    renderWithProviders(<CommandCard projectId="p1" command={CMD} canEdit={false} />);
    expect(screen.queryByRole("button", { name: /run|execute|ejecutar/i })).toBeNull();
    expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
    expect(screen.getByRole("button", { name: "Copy" })).toBeInTheDocument();
  });
});

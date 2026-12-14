import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setLocale } from "../../i18n";
import { mockApi, renderWithProviders } from "../../test-utils";
import { AsyncSelect } from "./AsyncSelect";

beforeEach(async () => {
  await setLocale("es-ES");
});
afterEach(() => vi.unstubAllGlobals());

function setup(props: Partial<React.ComponentProps<typeof AsyncSelect>> = {}) {
  const onChange = vi.fn();
  const fetchOptions = vi.fn(async (q: string) =>
    [
      { id: "a", label: "alpha" },
      { id: "b", label: "beta" },
    ].filter((o) => o.label.includes(q)),
  );
  renderWithProviders(
    <AsyncSelect
      id="s"
      ariaLabel="Host"
      value=""
      onChange={onChange}
      emptyLabel="—"
      searchPlaceholder="Buscar…"
      queryKey={["hosts", "p1", "options"]}
      fetchOptions={fetchOptions}
      {...props}
    />,
  );
  return { onChange, fetchOptions };
}

describe("AsyncSelect", () => {
  it("asks the server for matches as you type instead of filtering a fixed list", async () => {
    const { fetchOptions } = setup();
    expect(await screen.findByRole("option", { name: "alpha" })).toBeInTheDocument();
    await userEvent.setup().type(screen.getByPlaceholderText("Buscar…"), "bet");
    await waitFor(() => expect(fetchOptions).toHaveBeenLastCalledWith("bet"));
    await waitFor(() => expect(screen.queryByRole("option", { name: "alpha" })).toBeNull());
    expect(screen.getByRole("option", { name: "beta" })).toBeInTheDocument();
  });

  it("reports the chosen option, keeps the selected one visible and hides excluded ones", async () => {
    mockApi({});
    const { onChange } = setup({ value: "z", selected: { id: "z", label: "zulu (chosen)" }, exclude: ["b"] });
    expect(await screen.findByRole("option", { name: "zulu (chosen)" })).toBeInTheDocument();
    expect(await screen.findByRole("option", { name: "alpha" })).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "beta" })).toBeNull();
    await userEvent.setup().selectOptions(screen.getByLabelText("Host"), "a");
    expect(onChange).toHaveBeenCalledWith("a", { id: "a", label: "alpha" });
  });
});

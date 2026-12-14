import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { BarList } from "./BarList";

const wrap = (ui: JSX.Element) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe("BarList", () => {
  it("shows every value as text, scales bars to the largest and links filtered lists", () => {
    const { container } = wrap(
      <BarList
        ariaLabel="By severity"
        emptyText="No data"
        items={[
          { key: "critical", label: "Critical", value: 4, tone: "critical", to: "/vulnerabilities?severity=critical" },
          { key: "low", label: "Low", value: 2, tone: "low" },
          { key: "info", label: "Info", value: 0 },
        ]}
      />,
    );
    expect(screen.getByRole("list", { name: "By severity" })).toBeInTheDocument();
    expect(screen.getAllByTestId("bar-row")).toHaveLength(3);
    expect(screen.getByRole("link", { name: /Critical/ })).toHaveAttribute("href", "/vulnerabilities?severity=critical");
    const widths = Array.from(container.querySelectorAll("rect.fill-sev-critical, rect.fill-sev-low")).map((r) => r.getAttribute("width"));
    expect(widths).toEqual(["100", "50"]);
    expect(container.querySelector("[style]")).toBeNull(); // CSP forbids inline styles
  });

  it("renders the empty text when every value is zero", () => {
    wrap(<BarList ariaLabel="x" emptyText="No data" items={[{ key: "a", label: "A", value: 0 }]} />);
    expect(screen.getByText("No data")).toBeInTheDocument();
  });
});

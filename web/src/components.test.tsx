import { render, screen } from "@testing-library/react";
import {
  Badge,
  Empty,
  ErrorBox,
  label,
  Metric,
  number,
  pct,
  Progress,
} from "./components";

describe("manufacturing presentation", () => {
  it.each([
    [0.85, "85.0%"],
    [0, "0.0%"],
    [1, "100.0%"],
    [1.05, "105.0%"],
  ])("formats %s without hiding anomalies", (value, expected) =>
    expect(pct(value as number)).toBe(expected),
  );
  it.each([
    ["BREAKDOWN_MECH", "Breakdown mech"],
    ["RUNNING", "Running"],
    ["IN_PROGRESS", "In progress"],
  ])("formats %s", (value, expected) => expect(label(value)).toBe(expected));
  it("formats production counts", () => expect(number(12345.4)).toBe("12,345"));
  it("renders an accessible condition", () => {
    render(<Badge value="WEAR_ALERT" />);
    expect(screen.getByText("Wear alert")).toBeVisible();
  });
  it("renders a metric with explanation", () => {
    render(<Metric title="OEE" value="85%" note="Target met" />);
    expect(screen.getByText("85%")).toBeVisible();
    expect(screen.getByText("Target met")).toBeVisible();
  });
  it("announces request failures", () => {
    render(<ErrorBox error={new Error("API unavailable")} />);
    expect(screen.getByRole("alert")).toHaveTextContent("API unavailable");
  });
  it("does not show an error when healthy", () => {
    render(<ErrorBox error={null} />);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
  it.each([0, 10, 50, 100])(
    "exposes remaining life %s to assistive technology",
    (remaining) => {
      render(<Progress remaining={remaining} />);
      expect(screen.getByRole("progressbar")).toHaveAttribute(
        "aria-valuenow",
        String(remaining),
      );
    },
  );
  it("shows a useful empty state", () => {
    render(<Empty>No production data</Empty>);
    expect(screen.getByText("No production data")).toBeVisible();
  });
});

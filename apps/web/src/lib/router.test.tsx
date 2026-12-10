import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { Link, navigate, usePathname } from "./router";

function Where() {
  return <p data-testid="path">{usePathname()}</p>;
}

it("navigate() updates subscribers and history", () => {
  render(<Where />);
  act(() => navigate("/docs"));
  expect(screen.getByTestId("path").textContent).toBe("/docs");
  expect(window.location.pathname).toBe("/docs");
});

it("Link navigates without a full page load, and back works", () => {
  render(
    <>
      <Where />
      <Link href="/report">report</Link>
    </>,
  );
  fireEvent.click(screen.getByText("report"));
  expect(screen.getByTestId("path").textContent).toBe("/report");
  act(() => {
    window.history.pushState({}, "", "/");
    window.dispatchEvent(new PopStateEvent("popstate"));
  });
  expect(screen.getByTestId("path").textContent).toBe("/");
});

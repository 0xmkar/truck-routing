import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { HomePage } from "./HomePage.tsx";

describe("HomePage", () => {
  it("shows the hello heading", () => {
    render(<HomePage />);

    expect(screen.getByRole("heading", { level: 1, name: "Hello" })).toBeInTheDocument();
  });
});

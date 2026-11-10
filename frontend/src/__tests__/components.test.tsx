import React from "react";
import { describe, it, expect } from "vitest";
import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { Button } from "../components/ui/button";
import { Badge } from "../components/ui/badge";
import { Progress } from "../components/ui/progress";

describe("UI Primitives", () => {
  describe("Button Component", () => {
    it("renders children and handles variants", () => {
      render(<Button variant="default">Click Me</Button>);
      const btn = screen.getByRole("button", { name: "Click Me" });
      expect(btn).toBeInTheDocument();
      expect(btn).not.toBeDisabled();
    });

    it("disables button when isLoading is true", () => {
      render(<Button isLoading>Processing</Button>);
      const btn = screen.getByRole("button", { name: "Processing" });
      expect(btn).toBeDisabled();
    });
  });

  describe("Badge Component", () => {
    it("renders badge text with variant styles", () => {
      render(<Badge variant="success">Completed</Badge>);
      expect(screen.getByText("Completed")).toBeInTheDocument();
    });
  });

  describe("Progress Component", () => {
    it("renders progress bar within bounds", () => {
      const { container } = render(<Progress value={45} max={100} />);
      const indicator = container.querySelector(".h-full");
      expect(indicator).toBeInTheDocument();
      expect(indicator).toHaveStyle({ transform: "translateX(-55%)" });
    });
  });
});


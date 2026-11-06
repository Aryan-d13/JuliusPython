import { describe, it, expect } from "vitest";
import { formatDuration, formatBytes, formatRelativeTime, cn } from "../lib/utils";

describe("Frontend Utilities", () => {
  describe("cn", () => {
    it("merges tailwind classes and resolves conflicts correctly", () => {
      expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
      expect(cn("bg-red-500", undefined, null, "text-white")).toBe("bg-red-500 text-white");
    });
  });

  describe("formatDuration", () => {
    it("formats seconds into mm:ss properly", () => {
      expect(formatDuration(0)).toBe("0:00");
      expect(formatDuration(45)).toBe("0:45");
      expect(formatDuration(65)).toBe("1:05");
      expect(formatDuration(360)).toBe("6:00");
      expect(formatDuration(-5)).toBe("0:00");
    });
  });

  describe("formatBytes", () => {
    it("formats byte values into human-readable strings", () => {
      expect(formatBytes(0)).toBe("0 B");
      expect(formatBytes(1024)).toBe("1 KB");
      expect(formatBytes(1024 * 1024 * 5.5)).toBe("5.5 MB");
    });
  });

  describe("formatRelativeTime", () => {
    it("handles null or invalid date gracefully", () => {
      expect(formatRelativeTime(null)).toBe("Just now");
      expect(formatRelativeTime(undefined)).toBe("Just now");
      expect(formatRelativeTime("invalid-date")).toBe("Just now");
    });

    it("formats recent timestamps", () => {
      const now = new Date();
      expect(formatRelativeTime(now)).toBe("Just now");
    });
  });
});


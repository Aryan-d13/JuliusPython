import { describe, it, expect } from "vitest";
import {
  signInSchema,
  signUpSchema,
  forgotPasswordSchema,
  resetPasswordSchema,
} from "../lib/validations/auth";

describe("Auth Validation Schemas", () => {
  describe("signInSchema", () => {
    it("validates valid email and password", () => {
      const res = signInSchema.safeParse({
        email: "user@julius.ai",
        password: "ValidPassword123!",
      });
      expect(res.success).toBe(true);
    });

    it("rejects invalid email formats", () => {
      const res = signInSchema.safeParse({
        email: "not-an-email",
        password: "Password123!",
      });
      expect(res.success).toBe(false);
    });
  });

  describe("signUpSchema", () => {
    it("enforces password complexity rules and matching confirmation", () => {
      // Missing special character
      const invalidNoSpecial = signUpSchema.safeParse({
        email: "valid@julius.ai",
        password: "Password123",
        confirmPassword: "Password123",
      });
      expect(invalidNoSpecial.success).toBe(false);

      // Password mismatch
      const mismatch = signUpSchema.safeParse({
        email: "valid@julius.ai",
        password: "Password123!",
        confirmPassword: "DifferentPassword123!",
      });
      expect(mismatch.success).toBe(false);

      // Valid
      const valid = signUpSchema.safeParse({
        full_name: "Julius Creator",
        email: "valid@julius.ai",
        password: "Password123!",
        confirmPassword: "Password123!",
      });
      expect(valid.success).toBe(true);
    });
  });

  describe("forgotPasswordSchema", () => {
    it("validates email address correctly", () => {
      expect(forgotPasswordSchema.safeParse({ email: "creator@julius.ai" }).success).toBe(true);
      expect(forgotPasswordSchema.safeParse({ email: "bad-email" }).success).toBe(false);
    });
  });
});


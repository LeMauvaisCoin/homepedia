import { expect, test } from "bun:test";
import { parseClientEnv } from "./env-schema";

test("accepts a valid API URL", () => {
  const env = parseClientEnv({ VITE_API_URL: "http://localhost:8000" });

  expect(env.VITE_API_URL).toBe("http://localhost:8000");
});

test("accepts the same-origin development proxy", () => {
  expect(parseClientEnv({ VITE_API_URL: "/api" }).VITE_API_URL).toBe("/api");
});

test("rejects arbitrary relative API paths", () => {
  expect(() => parseClientEnv({ VITE_API_URL: "localhost" })).toThrow();
  expect(() => parseClientEnv({ VITE_API_URL: "/other" })).toThrow();
});

test("rejects a missing API URL", () => {
  expect(() => parseClientEnv({})).toThrow("Invalid environment variables");
});

test("treats an empty API URL as missing", () => {
  expect(() => parseClientEnv({ VITE_API_URL: "" })).toThrow(
    "Invalid environment variables",
  );
});

test("allows public exploration without Clerk configuration", () => {
  const env = parseClientEnv({
    VITE_API_URL: "/api",
    VITE_CLERK_PUBLISHABLE_KEY: "",
  });

  expect(env.VITE_CLERK_PUBLISHABLE_KEY).toBeUndefined();
});

test("accepts a Clerk publishable key", () => {
  const env = parseClientEnv({
    VITE_API_URL: "/api",
    VITE_CLERK_PUBLISHABLE_KEY: "pk_test_ZXhhbXBsZS50ZXN0JA==",
  });

  expect(env.VITE_CLERK_PUBLISHABLE_KEY).toBe("pk_test_ZXhhbXBsZS50ZXN0JA==");
});

import type { CollectionUpdate } from "@homepedia/api-client";
import { expect, test } from "bun:test";
import { collectionHistoryPage } from "./collection-history";

const liveSnapshot: CollectionUpdate = {
  worker: { available: true, last_heartbeat: "2026-12-01T20:00:00Z" },
  runs: [],
};

const historicalSnapshot: CollectionUpdate = {
  worker: { available: false, last_heartbeat: null },
  runs: [],
};

test("shows the live snapshot on the first page despite a polling failure", () => {
  expect(
    collectionHistoryPage(0, liveSnapshot, {
      status: "error",
      data: undefined,
      isFetching: false,
    }),
  ).toEqual({ state: "ready", snapshot: liveSnapshot });
});

test("shows a pending state while an older page loads despite an active live stream", () => {
  expect(
    collectionHistoryPage(20, liveSnapshot, {
      status: "pending",
      data: undefined,
      isFetching: true,
    }),
  ).toEqual({ state: "pending" });
});

test("hides stale rows when a historical page request fails and while it retries", () => {
  const failedRequest = {
    status: "error",
    data: historicalSnapshot,
    isFetching: false,
  } as const;

  expect(collectionHistoryPage(20, liveSnapshot, failedRequest)).toEqual({
    state: "error",
  });
  expect(
    collectionHistoryPage(20, liveSnapshot, {
      ...failedRequest,
      isFetching: true,
    }),
  ).toEqual({ state: "pending" });
});

test("shows rows for the requested older page after recovery", () => {
  expect(
    collectionHistoryPage(20, liveSnapshot, {
      status: "success",
      data: historicalSnapshot,
      isFetching: false,
    }),
  ).toEqual({ state: "ready", snapshot: historicalSnapshot });
});

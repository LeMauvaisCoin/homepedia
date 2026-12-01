import type { CollectionUpdate } from "@homepedia/api-client";

interface HistoryRequest {
  data: CollectionUpdate | undefined;
  status: "pending" | "error" | "success";
  isFetching: boolean;
}

type HistoryPage =
  | { state: "ready"; snapshot: CollectionUpdate }
  | { state: "pending" | "error" };

export function collectionHistoryPage(
  offset: number,
  liveSnapshot: CollectionUpdate | undefined,
  request: HistoryRequest,
) {
  if (offset === 0 && liveSnapshot) {
    return { state: "ready", snapshot: liveSnapshot } satisfies HistoryPage;
  }

  if (request.status === "success" && request.data) {
    return { state: "ready", snapshot: request.data } satisfies HistoryPage;
  }

  return {
    state:
      request.status === "error" && !request.isFetching ? "error" : "pending",
  } satisfies HistoryPage;
}

import { streamCollectionUpdates } from "@homepedia/api-client";
import { useEffect, useEffectEvent, useState } from "react";
import { z } from "zod";

export type SessionToken = () => Promise<string | null>;

const runSchema = z.object({
  id: z.number(),
  source: z.string(),
  status: z.enum([
    "todo",
    "doing",
    "stalled",
    "failed",
    "succeeded",
    "cancelled",
    "aborted",
  ]),
  snapshot_day: z.string(),
  requested_by: z.string(),
  requested_at: z.string(),
  started_at: z.string().nullable(),
  finished_at: z.string().nullable(),
  retry_of: z.number().nullable(),
  retried: z.boolean(),
  completed_files: z.number(),
  total_files: z.number().nullable(),
  manifest_run: z.string().nullable(),
  failure: z.string().nullable(),
});

const updateSchema = z.object({
  worker: z.object({
    available: z.boolean(),
    last_heartbeat: z.string().nullable(),
  }),
  runs: z.array(runSchema),
});

type CollectionSnapshot = z.infer<typeof updateSchema>;

export function useCollectionLive(
  getToken: SessionToken,
  onUpdate: (update: CollectionSnapshot) => void,
) {
  const [connected, setConnected] = useState(false);
  const getCurrentToken = useEffectEvent(getToken);
  const updateSnapshot = useEffectEvent(onUpdate);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;

    async function listen() {
      while (!signal.aborted) {
        const startedAt = Date.now();

        try {
          const token = await getCurrentToken();

          if (token && !signal.aborted) {
            const { stream } = await streamCollectionUpdates({
              auth: token,
              signal,
              sseMaxRetryAttempts: 1,
            });

            for await (const event of stream) {
              if (signal.aborted) break;

              updateSnapshot(updateSchema.parse(event));
              setConnected(true);
            }
          }
        } catch {
          setConnected(false);
        }

        if (signal.aborted) return;

        if (Date.now() - startedAt < 15_000) {
          setConnected(false);
          await waitToReconnect(signal);
        }
      }
    }

    void listen();

    return () => controller.abort();
  }, []);

  return connected;
}

function waitToReconnect(signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    function finish() {
      clearTimeout(timer);
      signal.removeEventListener("abort", finish);
      resolve();
    }

    const timer = setTimeout(finish, 2_000);
    signal.addEventListener("abort", finish, { once: true });
  });
}

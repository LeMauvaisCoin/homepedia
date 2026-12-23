import { client } from "@homepedia/api-client/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider, createRouter } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { AccountProvider } from "./auth";
import { env } from "./env";
import { routeTree } from "./routeTree.gen";
import "./styles.css";

client.setConfig({ baseUrl: env.VITE_API_URL });

function markPointerInput() {
  document.documentElement.toggleAttribute("data-pointer", true);
}

document.addEventListener("pointerdown", markPointerInput, true);

document.addEventListener("pointerover", markPointerInput, true);

document.addEventListener(
  "keydown",
  () => document.documentElement.toggleAttribute("data-pointer", false),
  true,
);

const queryClient = new QueryClient();

const router = createRouter({
  routeTree,
  context: { queryClient },
  defaultPreload: "intent",
  defaultPreloadStaleTime: 0,
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}

const root = document.getElementById("root");

if (!root) {
  throw new Error("#root element not found in index.html");
}

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AccountProvider>
        <RouterProvider router={router} />
      </AccountProvider>
    </QueryClientProvider>
  </StrictMode>,
);

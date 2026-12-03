FROM oven/bun:1.4.0 AS build

WORKDIR /app
COPY . .
# --ignore-scripts: the root `prepare` installs Git hooks, and there is no Git here.
RUN bun install --frozen-lockfile --ignore-scripts

# Public values only: they end up in the bundle. The API is served on the same
# origin under /api (Caddyfile).
ARG VITE_CLERK_PUBLISHABLE_KEY
ARG VITE_MAPBOX_TOKEN
ENV VITE_API_URL=/api
RUN cd apps/web && bun --bun run build

FROM caddy:2

COPY apps/web/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/apps/web/dist /srv

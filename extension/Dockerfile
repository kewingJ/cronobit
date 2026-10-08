# syntax=docker/dockerfile:1
# Build context: repository root. Builds the extension so nobody needs Node installed;
# `docker compose --profile tools run --rm extension-build` copies it to ./dist-extension.

FROM node:22-alpine
RUN corepack enable
WORKDIR /repo
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml tsconfig.base.json ./
COPY packages/ui/package.json packages/ui/
COPY packages/shared/package.json packages/shared/
COPY extension/package.json extension/
COPY extension/wxt.config.ts extension/
COPY extension/entrypoints extension/entrypoints
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile --filter @cronobit/extension...
COPY packages packages
COPY extension extension
RUN pnpm --filter @cronobit/extension build
# Copy the build to the mounted folder and give it to the host user (Linux bind mounts).
CMD ["sh", "-c", "rm -rf /out/* && cp -r extension/.output/chrome-mv3/. /out/ && chown -R ${HOST_UID:-0}:${HOST_GID:-0} /out && echo 'Extensión compilada en ./dist-extension'"]

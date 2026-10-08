import { fileURLToPath } from "node:url";

import { type BrowserContext, chromium, test as base } from "@playwright/test";

/** The e2e build: like production, but localhost is granted up front (no permission prompt). */
export const EXTENSION_DIR = fileURLToPath(
  new URL("../../extension/.output/chrome-mv3-e2e", import.meta.url),
);

type WorkerFixtures = { extensionContext: BrowserContext; extensionId: string };

/** One browser with the extension for the whole file: the steps build on each other. */
export const test = base
  .extend<object, WorkerFixtures>({
    extensionContext: [
      // eslint-disable-next-line no-empty-pattern -- Playwright needs the destructuring.
      async ({}, use) => {
        const context = await chromium.launchPersistentContext("", {
          channel: "chromium",
          locale: "es-ES",
          timezoneId: "America/Managua",
          args: [
            `--disable-extensions-except=${EXTENSION_DIR}`,
            `--load-extension=${EXTENSION_DIR}`,
          ],
        });
        await use(context);
        await context.close();
      },
      { scope: "worker" },
    ],
    extensionId: [
      async ({ extensionContext }, use) => {
        const worker =
          extensionContext.serviceWorkers()[0] ??
          (await extensionContext.waitForEvent("serviceworker"));
        await use(new URL(worker.url()).host);
      },
      { scope: "worker" },
    ],
  })
  .extend<{ context: BrowserContext }>({
    context: async ({ extensionContext }, use) => use(extensionContext),
  });

export { expect } from "@playwright/test";

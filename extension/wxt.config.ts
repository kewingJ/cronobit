import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "wxt";

// Public key generated once by scripts/extension-key.sh: it fixes the extension ID for the
// whole team (CORS, EXTENSION_ID). The private .pem never enters the repository.
const keyFile = resolve(__dirname, "extension-key.pub");
const key = existsSync(keyFile) ? readFileSync(keyFile, "utf8").trim() : undefined;

// No server URL is baked in: each user sets it during onboarding (self-hosted).
// `wxt build --mode e2e` (output in .output/chrome-mv3-e2e) also grants localhost up front:
// automated browsers cannot click Chrome's permission prompt.
export default defineConfig({
  modules: ["@wxt-dev/module-react"],
  imports: false,
  vite: () => ({ plugins: [tailwindcss()] }),
  manifest: ({ mode }) => ({
    name: "__MSG_extName__",
    description: "__MSG_extDescription__",
    default_locale: "es",
    minimum_chrome_version: "116",
    homepage_url: "https://github.com/kewingJ/cronobit",
    ...(key ? { key } : {}),
    permissions: ["storage", "alarms", "sidePanel", "idle", "notifications"],
    host_permissions: [
      "https://*.atlassian.net/*",
      ...(mode === "e2e" ? ["http://localhost/*", "http://127.0.0.1/*"] : []),
    ],
    optional_host_permissions: ["http://*/*", "https://*/*"],
    icons: {
      16: "icons/icon-16.png",
      32: "icons/icon-32.png",
      48: "icons/icon-48.png",
      128: "icons/icon-128.png",
    },
    action: {
      default_title: "__MSG_extName__",
      default_icon: {
        16: "icons/icon-16.png",
        32: "icons/icon-32.png",
      },
    },
  }),
});

import { readFile } from "node:fs/promises";

import { BASE_URL } from "../playwright.config";
import { ADMIN, Api, unique } from "../fixtures/api";
import { expect, test } from "../fixtures/extension";

const JIRA_ISSUE_URL = "https://cronobit-e2e.atlassian.net/browse/E2E-7";

test.describe.configure({ mode: "serial" });

test.beforeAll(async () => {
  await (await Api.login()).stopIfRunning();
});

test("onboarding: conectar el servidor e iniciar sesión", async ({ context, extensionId }) => {
  const page = await context.newPage();
  await page.goto(`chrome-extension://${extensionId}/onboarding.html`);
  await page.getByLabel("URL del servidor").fill(BASE_URL);
  await page.getByRole("button", { name: "Probar conexión" }).click();
  await expect(page.getByText(/Conectado a Cronobit/)).toBeVisible();

  await page.getByLabel("Email").fill(ADMIN.email);
  await page.getByLabel("Contraseña").fill(ADMIN.password);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("heading", { name: `Listo, ${ADMIN.name}` })).toBeVisible();
  await page.close();
});

test("iniciar y parar desde el popup", async ({ context, extensionId }) => {
  const description = unique("Diseño del popup");
  const popup = await context.newPage();
  await popup.goto(`chrome-extension://${extensionId}/popup.html`);

  const what = popup.getByRole("combobox", { name: "¿En qué estás trabajando?" });
  await what.fill(description);
  await what.press("Enter"); // free text: Enter starts the timer with it as the description
  await expect(popup.getByRole("button", { name: "Parar" })).toBeVisible();
  await expect
    .poll(async () => (await (await Api.login()).current())?.description)
    .toBe(description);

  await popup.getByRole("button", { name: "Parar" }).click();
  await expect(popup.getByRole("button", { name: "Iniciar" })).toBeVisible();
  await expect.poll(async () => (await Api.login()).current()).toBeNull();
  await popup.close();
});

test("sin conexión registra igual y sincroniza al volver", async ({ context, extensionId }) => {
  const description = unique("Trabajo sin red");
  // The server becomes unreachable for the extension (its service worker included).
  await context.route(`${BASE_URL}/api/**`, (route) => route.abort("internetdisconnected"));

  const popup = await context.newPage();
  await popup.goto(`chrome-extension://${extensionId}/popup.html`);
  const what = popup.getByRole("combobox", { name: "¿En qué estás trabajando?" });
  await what.fill(description);
  await what.press("Enter"); // free text: Enter starts the timer with it as the description
  await expect(popup.getByRole("button", { name: "Parar" })).toBeVisible();
  await popup.waitForTimeout(1500);
  await popup.getByRole("button", { name: "Parar" }).click();
  await expect(popup.getByText("Sin conexión")).toBeVisible();
  await expect(popup.getByRole("listitem").filter({ hasText: description })).toBeVisible();

  const api = await Api.login();
  expect((await api.recentEntries()).some((e) => e.description === description)).toBe(false);

  // Back online: opening the popup again sends what was waiting.
  await context.unroute(`${BASE_URL}/api/**`);
  await popup.reload();
  await expect(popup.getByText("En línea")).toBeVisible();
  await expect
    .poll(async () => (await api.recentEntries()).find((e) => e.description === description))
    .toMatchObject({ description, ended_at: expect.any(String) });
  await popup.close();
});

test("botón dentro de un issue de Jira", async ({ context }) => {
  const html = await readFile(new URL("../fixtures/jira-issue.html", import.meta.url), "utf8");
  await context.route("https://cronobit-e2e.atlassian.net/**", (route) =>
    route.fulfill({ contentType: "text/html", body: html }),
  );
  const page = await context.newPage();
  await page.goto(JIRA_ISSUE_URL);

  const button = page.getByRole("button", { name: "Iniciar" });
  await expect(button).toBeVisible();
  await button.click();
  // Without a Jira connection the timer still starts, with the issue key.
  await expect(page.getByRole("button", { name: "Parar el timer de este issue" })).toBeVisible();
  await expect
    .poll(async () => (await (await Api.login()).current())?.description ?? "")
    .toContain("E2E-7");

  await page.getByRole("button", { name: "Parar el timer de este issue" }).click();
  await expect(page.getByRole("button", { name: "Iniciar" })).toBeVisible();
  await expect.poll(async () => (await Api.login()).current()).toBeNull();
  await page.close();
});

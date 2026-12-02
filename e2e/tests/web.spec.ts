import { readFile } from "node:fs/promises";

import { expect, type Page, test } from "@playwright/test";

import { ADMIN, Api, unique } from "../fixtures/api";

async function signIn(page: Page, email = ADMIN.email, password = ADMIN.password) {
  await page.goto("/semana");
  await expect(page).toHaveURL(/\/login/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Contraseña").fill(password);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Semana" })).toBeVisible();
}

test.beforeEach(async () => {
  await (await Api.login()).stopIfRunning();
});

test("registrar una entrada, verla en el reporte y exportar el CSV", async ({ page }) => {
  // Projects come from Jira or the API (there is no project screen yet).
  const api = await Api.login();
  const project = await api.request<{ id: string }>("POST", "/projects", {
    name: unique("Portal"),
    color: "#3a3daf",
  });
  const taskTitle = unique("Pantalla de pagos");
  await api.request("POST", "/tasks", { title: taskTitle, project_id: project.id });

  await signIn(page);
  await page.getByRole("button", { name: "Agregar entrada" }).click();
  await page.getByLabel("Inicio", { exact: true }).fill("09:00");
  await page.getByLabel("Fin", { exact: true }).fill("10:30");
  await page.getByRole("combobox", { name: "Tarea (opcional)" }).fill(taskTitle);
  await page.getByRole("option", { name: taskTitle }).click();
  await page.getByLabel("Nota (comentario del worklog)").fill("Formulario de tarjeta");
  await page.getByRole("button", { name: "Guardar" }).click();

  const row = page.getByRole("listitem").filter({ hasText: taskTitle });
  await expect(row).toContainText("09:00–10:30");
  await expect(row).toContainText("Formulario de tarjeta");
  await expect(row).toContainText("1:30:00");

  await page.getByRole("link", { name: "Reportes" }).click();
  await page.getByLabel("Agrupar por").selectOption("task");
  await expect(page.getByRole("row").filter({ hasText: taskTitle })).toContainText("1:30:00");
  await page.getByRole("button", { name: "Ver como tabla" }).click();
  await expect(page.getByRole("button", { name: "Ver gráfico" })).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Exportar CSV" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(
    /^cronobit-\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.csv$/,
  );
  const csv = await readFile(await download.path(), "utf8");
  expect(csv.charCodeAt(0)).toBe(0xfeff); // BOM so Excel reads the accents
  expect(csv).toContain(taskTitle);
  expect(csv).toContain("Formulario de tarjeta");
});

test("iniciar y parar el timer desde la barra superior", async ({ page }) => {
  const description = unique("Revisión de PR");
  await signIn(page);

  await page.getByRole("combobox", { name: "¿En qué estás trabajando?" }).fill(description);
  await page.getByRole("button", { name: "Iniciar" }).click();
  await expect(page.getByRole("button", { name: "Parar" })).toBeVisible();
  await expect((await (await Api.login()).current())?.description).toBe(description);

  await page.getByRole("button", { name: "Parar" }).click();
  await expect(page.getByRole("button", { name: "Iniciar" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: description })).toBeVisible();
  expect(await (await Api.login()).current()).toBeNull();
});

test("la sesión sobrevive a recargar la página y vuelve a donde ibas", async ({ page }) => {
  await page.goto("/reportes");
  await expect(page).toHaveURL(/\/login\?next=%2Freportes/);
  await page.getByLabel("Email").fill(ADMIN.email);
  await page.getByLabel("Contraseña").fill(ADMIN.password);
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Reportes" })).toBeVisible();

  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Reportes" })).toBeVisible();

  await page.getByRole("button", { name: "Cerrar sesión" }).click();
  await expect(page).toHaveURL(/\/login/);
  await page.goto("/semana");
  await expect(page).toHaveURL(/\/login/);
});

test("invitar a alguien y que entre con el enlace", async ({ page, browser }) => {
  const suffix = Date.now().toString(36);
  const email = `persona-${suffix}@example.com`;
  // Unique name: the stack keeps data between retries, and the name also shows in the sidebar.
  const name = `Beto ${suffix}`;
  await signIn(page);
  await page.getByRole("link", { name: "Equipo" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByRole("combobox", { name: "Rol", exact: true }).selectOption("member");
  await page.getByRole("button", { name: "Invitar" }).click();
  const link = await page.getByLabel("Enlace de invitación").inputValue();
  expect(link).toMatch(/\/invite\/[\w-]+$/);
  await expect(page.getByRole("listitem").filter({ hasText: email })).toBeVisible();

  const guest = await browser.newContext({ locale: "es-ES" });
  const invited = await guest.newPage();
  await invited.goto(new URL(new URL(link).pathname, page.url()).toString());
  await invited.getByLabel("Tu nombre").fill(name);
  await invited.getByLabel(/Contraseña/).fill("beto-pass-123");
  await invited.getByRole("button", { name: /Crear cuenta/ }).click();
  await expect(invited.getByRole("heading", { level: 1, name: "Semana" })).toBeVisible();

  // A member sees the team but cannot change it.
  await invited.getByRole("link", { name: "Equipo" }).click();
  await expect(invited.getByRole("row").filter({ hasText: name })).toBeVisible();
  await expect(invited.getByRole("button", { name: "Invitar" })).toHaveCount(0);
  await guest.close();
});

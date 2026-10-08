import { ADMIN } from "./fixtures/api";
import { BASE_URL } from "./playwright.config";

/** Waits for the stack and creates the first administrator (once per database). */
export default async function globalSetup(): Promise<void> {
  const deadline = Date.now() + 120_000;
  for (;;) {
    try {
      const response = await fetch(`${BASE_URL}/api/v1/health`);
      if (response.ok) break;
    } catch {
      // not up yet
    }
    if (Date.now() > deadline) throw new Error(`Cronobit is not answering at ${BASE_URL}`);
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
  const response = await fetch(`${BASE_URL}/api/v1/auth/bootstrap`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ ...ADMIN, org_name: "Equipo E2E" }),
  });
  if (!response.ok && response.status !== 409) {
    throw new Error(`bootstrap failed: ${response.status} ${await response.text()}`);
  }
}

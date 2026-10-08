/** Small API helper for arranging data and checking what reached the server. */
import { BASE_URL } from "../playwright.config";

export const ADMIN = { email: "admin@example.com", password: "e2e-admin-pass", name: "Ana E2E" };

export class Api {
  private constructor(private readonly token: string) {}

  static async login(email = ADMIN.email, password = ADMIN.password): Promise<Api> {
    const response = await fetch(`${BASE_URL}/api/v1/auth/login`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!response.ok) throw new Error(`login failed: ${response.status}`);
    const { access_token } = (await response.json()) as { access_token: string };
    return new Api(access_token);
  }

  async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const response = await fetch(`${BASE_URL}/api/v1${path}`, {
      method,
      headers: { "content-type": "application/json", authorization: `Bearer ${this.token}` },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    const text = await response.text();
    if (!response.ok) throw new Error(`${method} ${path}: ${response.status} ${text}`);
    return (text ? JSON.parse(text) : null) as T;
  }

  /** Entries of the last day, newest first. */
  async recentEntries(): Promise<
    Array<{
      id: string;
      description: string;
      ended_at: string | null;
      task: { key: string | null } | null;
    }>
  > {
    const from = new Date(Date.now() - 86_400_000).toISOString();
    const to = new Date(Date.now() + 3_600_000).toISOString();
    const page = await this.request<{ items: never[] }>(
      "GET",
      `/time-entries?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&limit=200`,
    );
    return page.items;
  }

  async current(): Promise<{ id: string; description: string } | null> {
    return this.request("GET", "/time-entries/current");
  }

  async stopIfRunning(): Promise<void> {
    if (await this.current()) await this.request("POST", "/time-entries/current/stop", {});
  }
}

/** A suffix that keeps names unique across runs on the same database. */
export function unique(label: string): string {
  return `${label} ${Date.now().toString(36)}`;
}

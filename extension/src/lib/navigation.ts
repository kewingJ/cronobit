import { browser } from "wxt/browser";

export function openOnboarding(): void {
  void browser.tabs.create({ url: browser.runtime.getURL("/onboarding.html") });
}

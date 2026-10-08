import { browser } from "wxt/browser";

/** Side panel lives behind this module: Firefox uses `sidebar_action` instead. */
export async function openSidePanel(windowId: number): Promise<void> {
  const sidePanel = (
    browser as unknown as { sidePanel?: { open(o: { windowId: number }): Promise<void> } }
  ).sidePanel;
  if (sidePanel) await sidePanel.open({ windowId });
}

export async function configureSidePanel(): Promise<void> {
  const sidePanel = (
    browser as unknown as {
      sidePanel?: { setPanelBehavior(o: { openPanelOnActionClick: boolean }): Promise<void> };
    }
  ).sidePanel;
  // The toolbar icon opens the popup; the panel opens from the popup's "Abrir panel".
  await sidePanel?.setPanelBehavior({ openPanelOnActionClick: false });
}

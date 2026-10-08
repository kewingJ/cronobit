import { ApiError } from "@cronobit/shared";

import i18n from "../i18n";
import { MessageError } from "./messages";

/**
 * A message for the person, in their language, from an error or an error code. Server
 * messages are English and meant for logs, so only their `reason` and `code` are used.
 */
export function errorText(error: unknown, fallback?: string): string {
  const codes: string[] = [];
  if (error instanceof ApiError) {
    if (error.reason) codes.push(error.reason);
    codes.push(error.code);
  } else if (error instanceof MessageError) {
    codes.push(error.code);
  } else if (typeof error === "string") {
    codes.push(error);
  }
  for (const code of codes) {
    if (i18n.exists(`errors.${code}`)) return i18n.t(`errors.${code}`);
  }
  return fallback ?? i18n.t("errors.unknown");
}

import { apiClient } from "../lib/api";
import { send } from "../lib/messages";

/** API client for extension pages: tokens come from the background, which owns the refresh. */
export function pageApi() {
  return apiClient((force) => send({ type: "GET_ACCESS_TOKEN", force }));
}

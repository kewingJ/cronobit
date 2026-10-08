import { ApiError } from "@cronobit/shared";
import { beforeAll, describe, expect, it } from "vitest";

import i18n from "../i18n";
import { errorText } from "./error-text";
import { MessageError } from "./messages";

describe("errorText", () => {
  beforeAll(async () => {
    await i18n.changeLanguage("es");
  });

  it("prefers the server reason, then the code", () => {
    const withReason = new ApiError(409, "conflict", "x", { reason: "already_member" });
    expect(errorText(withReason)).toBe("Esa persona ya es miembro del equipo.");
    expect(errorText(new ApiError(404, "not_found", "Entry not found"))).toMatch(/ya no existe/);
  });

  it("translates background and stored codes", () => {
    expect(errorText(new MessageError("not_signed_in", "Sign in"))).toMatch(/Inicia sesión/);
    expect(errorText("validation_failed")).toMatch(/Revisa/);
  });

  it("never shows the raw English message", () => {
    expect(errorText(new ApiError(500, "http_error", "Internal Server Error"))).toBe(
      i18n.t("errors.unknown"),
    );
    expect(errorText(new Error("boom"), "Otra cosa")).toBe("Otra cosa");
  });
});

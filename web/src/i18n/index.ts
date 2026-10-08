import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import en from "./en.json";
import es from "./es.json";

export const supportedLanguages = ["es", "en"] as const;

function detectLanguage(): string {
  const preferred = navigator.language.slice(0, 2);
  return (supportedLanguages as readonly string[]).includes(preferred) ? preferred : "es";
}

void i18n.use(initReactI18next).init({
  resources: { es: { translation: es }, en: { translation: en } },
  lng: detectLanguage(),
  fallbackLng: "es",
  interpolation: { escapeValue: false },
});

export default i18n;

import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";

export function NotFound() {
  const { t } = useTranslation();
  return (
    <main className="flex min-h-[50vh] flex-col items-center justify-center gap-3 text-text">
      <p className="text-base">{t("notFound")}</p>
      <Link to="/semana" className="text-sm font-medium text-accent hover:underline">
        {t("nav.week")}
      </Link>
    </main>
  );
}

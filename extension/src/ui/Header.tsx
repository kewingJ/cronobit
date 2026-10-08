import { useTranslation } from "react-i18next";

import { StatusLine } from "./StatusLine";

export function Header() {
  const { t } = useTranslation();
  return (
    <header className="flex items-center justify-between">
      <span className="flex items-center gap-2">
        <img src="/icons/icon-32.png" alt="" className="size-5" />
        <span className="text-[15px] font-semibold tracking-[-0.01em]">{t("app.name")}</span>
      </span>
      <StatusLine />
    </header>
  );
}

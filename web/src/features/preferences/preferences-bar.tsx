import { useLocale, useTranslations } from "next-intl";
import { SelectField } from "@/components/ui/select-field";
import { LOCALE_NAMES, LOCALES } from "@/i18n/locales";
import { THEME_CHOICES, type ThemeChoice } from "@/theme/theme-choice";
import styles from "./preferences-bar.module.css";
import { saveLocale, saveTheme } from "./save-preferences";

export function PreferencesBar({ theme }: { readonly theme: ThemeChoice }) {
  const text = useTranslations("preferences");
  const locales = LOCALES.map((locale) => ({
    value: locale,
    label: LOCALE_NAMES[locale],
    lang: locale,
  }));
  const themes = THEME_CHOICES.map((choice) => ({ value: choice, label: text(choice) }));
  return (
    <div className={styles.bar}>
      <SelectField
        label={text("language")}
        value={useLocale()}
        options={locales}
        onSelect={saveLocale}
      />
      <SelectField
        label={text("theme")}
        value={theme}
        options={themes}
        onSelect={saveTheme}
      />
    </div>
  );
}

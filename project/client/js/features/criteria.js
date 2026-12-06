// Display formatting for dynamic criterion values, driven by value_type and unit only,
// so criteria added later render without code changes.
import { euros, number, percent } from "../core/format.js";
import { t, tOr } from "../core/i18n.js";

export function formatCriterionValue(criterion) {
  const { value_type: type, unit } = criterion;
  if (type === "boolean") {
    if (criterion.bool_value === null || criterion.bool_value === undefined) return "—";
    return criterion.bool_value ? t("common.yes") : t("common.no");
  }
  if (type === "enum" || type === "text") {
    const raw = criterion.text_value;
    return raw ? tOr(`enum.${raw}`, raw.replaceAll("_", " ")) : "—";
  }
  const value = criterion.num_value;
  if (value === null || value === undefined) return "—";
  switch (unit) {
    case "EUR":
      return euros(value);
    case "EUR/mo":
      return t("common.perMonth", { amount: euros(value) });
    case "EUR/yr":
      return t("common.perYear", { amount: euros(value) });
    case "%":
      return percent(value);
    case "1-10":
      return `${number(value, 1)}/10`;
    case "1-100":
      return `${number(value)}/100`;
    case "grade/20":
      return `${number(value, 1)}/20`;
    default:
      return number(value, 1);
  }
}

export const countFormat = new Intl.NumberFormat("fr-FR");

const unitFormat = new Intl.NumberFormat("fr-FR", {
  maximumFractionDigits: 0,
});

export function formatUnit(value: number | null | undefined, unit = "€") {
  return value == null
    ? "Non disponible"
    : `${unitFormat.format(value)} ${unit}`;
}

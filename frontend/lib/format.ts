/** Formatage français des valeurs — mono + « 1 234,56 » partout. */

const nf = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
const nf2 = new Intl.NumberFormat("fr-FR", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function fmtNum(value: number): string {
  return nf.format(value);
}

/** Valeur de cellule telle qu'affichée dans les tableaux. */
export function fmtCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return fmtNum(value);
  return String(value);
}

/** Delta signé, toujours 2 décimales (montants). */
export function fmtSigned(value: number): string {
  const sign = value > 0 ? "+ " : value < 0 ? "− " : "";
  return sign + nf2.format(Math.abs(value));
}

/** Suffixe € si la colonne ressemble à un montant. */
export function moneySuffix(column: string): string {
  const n = column.toLowerCase();
  return /total|montant|prix|pu|€/.test(n) ? " €" : "";
}

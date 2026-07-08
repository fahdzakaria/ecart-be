/**
 * Maquette statique de direction design (Phase 1) — à valider avant la
 * Phase 3. Données figées, reprises du vrai résultat moteur sur les
 * métrés de démo. Style « document technique » : papier, serif de
 * caractère pour les titres, mono pour les chiffres, hairlines, tableaux
 * denses type FT — pas de dark glassy ni de dégradés.
 */

const serif = { fontFamily: '"Iowan Old Style", "Palatino Linotype", Palatino, Georgia, serif' };
const mono = { fontFamily: '"IBM Plex Mono", ui-monospace, "SF Mono", Menlo, monospace' };

const GREEN = "#2F6B46";
const RED = "#A3332E";
const AMBER = "#8A6D1F";
const RULE = "#D8D5CC";
const MUTED = "#6E6A61";

type Row = {
  status: "added" | "removed" | "modified" | "unchanged";
  num: string;
  label: string;
  lot: string;
  u: string;
  qty: string;
  pu: string;
  total: string;
  delta?: string;
  note?: string;
};

const ROWS: Row[] = [
  { status: "removed", num: "1.5", label: "Remblais d'apport compactés", lot: "01", u: "m³", qty: "180", pu: "22,00", total: "3 960,00", delta: "− 3 960,00" },
  { status: "modified", num: "2.2", label: "Semelles filantes BA C25/30", lot: "02", u: "m³", qty: "48,5 → 56,2", pu: "185,00", total: "8 972,50 → 10 397,00", delta: "+ 1 424,50" },
  { status: "modified", num: "2.5", label: "Armatures HA pour fondations", lot: "02", u: "kg", qty: "8 200", pu: "1,45 → 1,52", total: "11 890,00 → 12 464,00", delta: "+ 574,00" },
  { status: "added", num: "2.6", label: "Puits de fondation Ø 800 (aléa géotechnique)", lot: "02", u: "m³", qty: "12", pu: "210,00", total: "2 520,00", delta: "+ 2 520,00" },
  { status: "removed", num: "3.2", label: "Film polyane 200 µ sous dallage", lot: "03", u: "m²", qty: "620", pu: "1,80", total: "1 116,00", delta: "− 1 116,00" },
  { status: "modified", num: "5.3 → 5.4", label: "Linteaux BA coulés en place", lot: "05", u: "ml", qty: "46", pu: "72,00", total: "3 312,00", note: "rapproché par libellé · 95 %" },
  { status: "modified", num: "6.2", label: "Dalle pleine BA ép. 20 cm — R+2", lot: "06", u: "m²", qty: "505 → 522", pu: "98,00", total: "49 490,00", delta: "0,00", note: "⚠ total non recalculé" },
  { status: "added", num: "6.6", label: "Balcons préfabriqués BA", lot: "06", u: "u", qty: "16", pu: "780,00", total: "12 480,00", delta: "+ 12 480,00" },
  { status: "unchanged", num: "7.1", label: "Escalier BA préfabriqué (volée + palier)", lot: "07", u: "u", qty: "10", pu: "1 450,00", total: "14 500,00" },
];

const STATUS_STYLE: Record<Row["status"], { label: string; color: string; bg: string }> = {
  added: { label: "AJOUTÉ", color: GREEN, bg: "#EDF3EE" },
  removed: { label: "SUPPRIMÉ", color: RED, bg: "#F7ECEB" },
  modified: { label: "MODIFIÉ", color: AMBER, bg: "#F5EFDD" },
  unchanged: { label: "—", color: MUTED, bg: "transparent" },
};

function Counter({ n, label, color }: { n: string; label: string; color?: string }) {
  return (
    <div className="flex items-baseline gap-2 border-l pl-4" style={{ borderColor: RULE }}>
      <span className="text-2xl" style={{ ...mono, color: color ?? "inherit" }}>{n}</span>
      <span className="text-[11px] uppercase tracking-widest" style={{ color: MUTED }}>{label}</span>
    </div>
  );
}

export default function DesignMockup() {
  return (
    <main className="mx-auto max-w-6xl px-8 pb-24 pt-10">
      {/* ---- barre de titre -------------------------------------------- */}
      <header className="flex items-baseline justify-between border-b pb-4" style={{ borderColor: "#1C1B18" }}>
        <div className="flex items-baseline gap-4">
          <h1 className="text-2xl" style={serif}>ÉcartBE</h1>
          <span className="text-[11px] uppercase tracking-widest" style={{ color: MUTED }}>
            Comparateur de fichiers Excel
          </span>
        </div>
        <span className="border px-2 py-1 text-[10px] uppercase tracking-widest"
          style={{ ...mono, borderColor: RULE, color: MUTED }}>
          Synthèse par règles — sans clé API
        </span>
      </header>

      {/* ---- fichiers comparés ----------------------------------------- */}
      <section className="mt-6 grid grid-cols-2 gap-px border" style={{ borderColor: RULE, backgroundColor: RULE }}>
        {[
          ["A", "metre_R+4_indice_A.xlsx", "Métré GO · 30 lignes · en-têtes ligne 4"],
          ["B", "metre_R+4_indice_B.xlsx", "Métré GO · 32 lignes · en-têtes ligne 4"],
        ].map(([badge, name, meta]) => (
          <div key={badge} className="flex items-center gap-3 bg-[#FAF9F6] px-4 py-3">
            <span className="flex h-6 w-6 items-center justify-center border text-xs"
              style={{ ...mono, borderColor: "#1C1B18" }}>{badge}</span>
            <div>
              <p className="text-sm" style={mono}>{name}</p>
              <p className="text-[11px]" style={{ color: MUTED }}>{meta}</p>
            </div>
          </div>
        ))}
      </section>

      {/* ---- synthèse ---------------------------------------------------- */}
      <section className="mt-8 flex items-end justify-between">
        <div className="flex gap-8">
          <Counter n="4" label="ajoutés" color={GREEN} />
          <Counter n="2" label="supprimés" color={RED} />
          <Counter n="8" label="modifiés" color={AMBER} />
          <Counter n="20" label="inchangés" />
        </div>
        <div className="text-right">
          <p className="text-[11px] uppercase tracking-widest" style={{ color: MUTED }}>
            Impact total (colonne Total)
          </p>
          <p className="whitespace-nowrap text-3xl" style={{ ...mono, color: GREEN }}>+ 18 726,50 €</p>
          <p className="text-[11px]" style={{ ...mono, color: MUTED }}>41,2 % des lignes touchées</p>
        </div>
      </section>

      {/* ---- filtres (maquette) ------------------------------------------ */}
      <div className="mt-8 flex items-center gap-2 border-y py-2 text-[11px] uppercase tracking-wider"
        style={{ ...mono, borderColor: RULE, color: MUTED }}>
        <span className="border px-2 py-0.5" style={{ borderColor: "#1C1B18", color: "#1C1B18" }}>Tous</span>
        <span className="px-2 py-0.5">Ajoutés</span>
        <span className="px-2 py-0.5">Supprimés</span>
        <span className="px-2 py-0.5">Modifiés</span>
        <span className="ml-4 border-l pl-4" style={{ borderColor: RULE }}>Lot : tous</span>
        <span className="ml-auto" style={{ color: RULE }}>Rechercher un poste…</span>
      </div>

      {/* ---- tableau des écarts ------------------------------------------ */}
      <table className="mt-0 w-full border-collapse text-[13px]">
        <thead>
          <tr className="text-left text-[10px] uppercase tracking-widest" style={{ color: MUTED }}>
            {["Écart", "N°", "Désignation", "Lot", "U", "Quantité", "PU (€)", "Total (€)", "Δ (€)"].map((h, i) => (
              <th key={h} className={`border-b py-2 pr-3 font-normal ${i >= 5 ? "text-right" : ""}`}
                style={{ borderColor: "#1C1B18" }}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map((row, idx) => {
            const s = STATUS_STYLE[row.status];
            return (
              <tr key={idx} style={{ backgroundColor: s.bg }}>
                <td className="border-b py-1.5 pr-3" style={{ borderColor: RULE }}>
                  <span className="text-[10px] tracking-widest" style={{ ...mono, color: s.color }}>{s.label}</span>
                </td>
                <td className="border-b py-1.5 pr-3" style={{ ...mono, borderColor: RULE }}>{row.num}</td>
                <td className="border-b py-1.5 pr-3" style={{ borderColor: RULE }}>
                  {row.label}
                  {row.note && (
                    <span className="ml-2 text-[11px]" style={{ ...mono, color: row.note.startsWith("⚠") ? RED : MUTED }}>
                      {row.note}
                    </span>
                  )}
                </td>
                <td className="border-b py-1.5 pr-3" style={{ ...mono, borderColor: RULE, color: MUTED }}>{row.lot}</td>
                <td className="border-b py-1.5 pr-3" style={{ borderColor: RULE, color: MUTED }}>{row.u}</td>
                <td className="whitespace-nowrap border-b py-1.5 pr-3 text-right" style={{ ...mono, borderColor: RULE }}>{row.qty}</td>
                <td className="whitespace-nowrap border-b py-1.5 pr-3 text-right" style={{ ...mono, borderColor: RULE }}>{row.pu}</td>
                <td className="whitespace-nowrap border-b py-1.5 pr-3 text-right" style={{ ...mono, borderColor: RULE }}>{row.total}</td>
                <td className="whitespace-nowrap border-b py-1.5 text-right" style={{ ...mono, borderColor: RULE, color: row.delta?.startsWith("−") ? RED : row.delta === "0,00" ? MUTED : GREEN }}>
                  {row.delta ?? ""}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      {/* ---- anomalies ---------------------------------------------------- */}
      <section className="mt-10 grid grid-cols-[1fr_260px] gap-10">
        <div>
          <h2 className="text-lg" style={serif}>Anomalies détectées</h2>
          <ul className="mt-3 space-y-0 text-[13px]">
            {[
              ["ERREUR", RED, "Clé « 4.4 » en double dans B — Réservations et incorporations (lignes 21 et 22)."],
              ["ERREUR", RED, "Incohérence 6.2 : 522 × 98,00 = 51 156,00 mais Total vaut 49 490,00."],
              ["ALERTE", AMBER, "PU et Total vides sur 7.5 — Reprise rampe PMR du parvis (à chiffrer)."],
              ["ALERTE", AMBER, "Valeur atypique en Quantité : 8 200 (armatures, kg) — unité à vérifier."],
            ].map(([tag, color, text], i) => (
              <li key={i} className="flex gap-3 border-b py-2" style={{ borderColor: RULE }}>
                <span className="mt-0.5 text-[10px] tracking-widest" style={{ ...mono, color: color as string }}>{tag}</span>
                <span>{text}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h2 className="text-lg" style={serif}>Exports</h2>
          <div className="mt-3 space-y-2">
            <button className="w-full border px-3 py-2 text-left text-[12px] uppercase tracking-wider"
              style={{ ...mono, borderColor: "#1C1B18" }}>
              ↓ Rapport Excel (.xlsx)
            </button>
            <button className="w-full border px-3 py-2 text-left text-[12px] uppercase tracking-wider"
              style={{ ...mono, borderColor: RULE, color: MUTED }}>
              ↓ Écarts bruts (.csv)
            </button>
            <button className="w-full border px-3 py-2 text-left text-[12px] uppercase tracking-wider"
              style={{ ...mono, borderColor: RULE, color: MUTED }}>
              ✦ Analyse IA
            </button>
          </div>
          <p className="mt-4 text-[11px] leading-relaxed" style={{ color: MUTED }}>
            L'analyse IA ne reçoit que des agrégats — jamais le contenu
            complet des fichiers.
          </p>
        </div>
      </section>

      <footer className="mt-16 border-t pt-3 text-[10px] uppercase tracking-widest"
        style={{ ...mono, borderColor: RULE, color: MUTED }}>
        Maquette de direction design — Phase 1 · les données ci-dessus sont celles de la démo R+4
      </footer>
    </main>
  );
}

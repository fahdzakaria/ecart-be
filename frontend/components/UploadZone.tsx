"use client";

import { useRef, useState } from "react";

type Props = {
  busy: boolean;
  onFiles: (fileA: File, fileB: File) => void;
  onDemo: () => void;
};

const ACCEPT = ".xlsx,.xls,.csv";

function Slot({
  label,
  hint,
  file,
  onFile,
}: {
  label: string;
  hint: string;
  file: File | null;
  onFile: (f: File) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  return (
    <button
      type="button"
      onClick={() => input.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        const dropped = e.dataTransfer.files[0];
        if (dropped) onFile(dropped);
      }}
      className={`flex min-h-36 flex-col items-center justify-center gap-2 border border-dashed px-6 py-8 text-center transition-colors ${
        over ? "border-ink bg-mod-bg" : "border-rule bg-white/40 hover:border-muted"
      }`}
    >
      <span className="flex h-7 w-7 items-center justify-center border border-ink font-mono text-sm">
        {label}
      </span>
      {file ? (
        <span className="font-mono text-sm">{file.name}</span>
      ) : (
        <>
          <span className="text-sm">Glissez le fichier {hint}</span>
          <span className="text-xs text-muted">ou cliquez — .xlsx, .xls, .csv (50 Mo max)</span>
        </>
      )}
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        className="hidden"
        onChange={(e) => {
          const picked = e.target.files?.[0];
          if (picked) onFile(picked);
          e.target.value = "";
        }}
      />
    </button>
  );
}

export default function UploadZone({ busy, onFiles, onDemo }: Props) {
  const [fileA, setFileA] = useState<File | null>(null);
  const [fileB, setFileB] = useState<File | null>(null);

  function submit(a: File | null, b: File | null) {
    if (a && b) onFiles(a, b);
  }

  return (
    <section className="mt-10">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Slot label="A" hint="d'origine (indice A)" file={fileA}
          onFile={(f) => { setFileA(f); submit(f, fileB); }} />
        <Slot label="B" hint="révisé (indice B)" file={fileB}
          onFile={(f) => { setFileB(f); submit(fileA, f); }} />
      </div>
      <div className="mt-6 flex items-center gap-4">
        <div className="h-px flex-1 bg-rule" />
        <button
          type="button"
          onClick={onDemo}
          disabled={busy}
          className="border border-ink px-4 py-2 font-mono text-xs uppercase tracking-wider hover:bg-ink hover:text-paper disabled:opacity-50"
        >
          {busy ? "Chargement…" : "Charger l'exemple — métré R+4"}
        </button>
        <div className="h-px flex-1 bg-rule" />
      </div>
    </section>
  );
}

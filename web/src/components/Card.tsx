import type { ReactNode } from 'react';

interface Props { title: string; note?: string; children: ReactNode }

export default function Card({ title, note, children }: Props) {
  return (
    <section className="rounded-xl border border-line bg-white shadow-xs">
      <div className="border-b border-line px-5 py-4">
        <h2 className="font-semibold">{title}</h2>
        {note && <p className="mt-0.5 text-sm text-mut">{note}</p>}
      </div>
      {children}
    </section>
  );
}

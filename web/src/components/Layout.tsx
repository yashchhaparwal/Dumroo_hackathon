import { Activity, DatabaseZap, type LucideIcon, MessageCircleQuestion, ShieldCheck } from 'lucide-react';
import type { ReactNode } from 'react';

export type View = 'ask' | 'data';

const PAGES: { view: View; title: string; icon: LucideIcon }[] = [
  { view: 'ask', title: 'Ask a question', icon: MessageCircleQuestion },
  { view: 'data', title: 'Data quality', icon: DatabaseZap },
];

interface Props { view: View; demo: boolean; onChange: (view: View) => void; children: ReactNode }

export default function Layout({ view, demo, onChange, children }: Props) {
  return (
    <div className="min-h-screen lg:pl-62">
      <aside className="flex flex-col bg-side text-slate-300 lg:fixed lg:inset-y-0 lg:left-0 lg:w-62">
        <div className="flex items-center gap-3 px-5 py-4 lg:py-6">
          <span className="grid size-10 shrink-0 place-items-center rounded-full border-2 border-accent text-violet-300">
            <Activity size={20} aria-hidden />
          </span>
          <p className="font-semibold leading-tight text-white">Mini Clinical<br />Data Platform</p>
        </div>
        <nav aria-label="Pages" className="flex gap-1 px-3 pb-3 lg:flex-col">
          {PAGES.map(({ view: page, title, icon: Icon }) => (
            <button
              key={page} type="button" onClick={() => onChange(page)}
              aria-current={view === page ? 'page' : undefined}
              className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium hover:bg-white/5 aria-[current]:bg-accent/30 aria-[current]:text-white"
            >
              <Icon size={18} aria-hidden /> {title}
            </button>
          ))}
        </nav>
        <p className="mt-auto hidden border-t border-side-line p-5 text-xs leading-relaxed text-slate-400 lg:block">
          {demo ? 'All patients here are made up by the project’s own generator.' : 'All patients are synthetic. Coherent Data Set, MITRE, CC BY 4.0.'}
        </p>
      </aside>

      <header className="flex flex-wrap items-center justify-between gap-3 bg-side px-5 py-4 text-white lg:sticky lg:top-0 lg:z-10 lg:px-8">
        <h1 className="text-lg font-semibold">{PAGES.find((p) => p.view === view)?.title}</h1>
        <span className="flex items-center gap-2 rounded-full border border-emerald-700 bg-emerald-950 px-3 py-1 text-xs font-medium text-emerald-300">
          <ShieldCheck size={14} aria-hidden /> Counts only, groups under 10 refused
        </span>
      </header>
      {demo && (
        <p className="border-b border-line bg-accent-soft px-5 py-3 text-sm lg:px-8">
          <b>Demo site with 600 made-up patients.</b> Counts here differ from the hackathon dataset, where the research answer is 66.
        </p>
      )}
      <main className="mx-auto max-w-7xl p-4 lg:p-8">{children}</main>
    </div>
  );
}

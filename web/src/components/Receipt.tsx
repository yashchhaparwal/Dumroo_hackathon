import { ShieldAlert } from 'lucide-react';
import { capital, type ReadyQuestion } from '../question.ts';
import type { CountResult } from '../types.ts';
import Card from './Card.tsx';

export interface Answer extends Omit<ReadyQuestion, 'query'> { result: CountResult }

const show = (n: number | string) => (typeof n === 'number' ? n.toLocaleString('en') : n);

export default function Receipt({ answer, stale }: { answer: Answer; stale: boolean }) {
  const { result } = answer;
  return (
    <Card title={result.refused ? 'Answer' : 'How the count was reached'}>
      {stale && <p className="bg-accent-soft px-5 py-3 text-sm">The question has changed. Count again to update this.</p>}
      <div className={stale ? 'p-5 opacity-40' : 'p-5'}>
        {result.refused ? <Refusal /> : <Steps {...answer} result={result} />}
      </div>
    </Card>
  );
}

function Refusal() {
  return (
    <>
      <p className="flex items-center gap-2 text-xl font-semibold text-stop"><ShieldAlert size={22} aria-hidden /> Count refused</p>
      <p className="mt-3 text-sm">This count would describe fewer than 10 patients, either alone or when compared with an earlier answer. A group that small could point to a real person.</p>
      <p className="mt-3 text-sm text-mut">The reply is the same in every case, so it gives nothing away. Try a clearly different question.</p>
    </>
  );
}

function Steps({ result, labels, names }: Answer & { result: Extract<CountResult, { refused: false }> }) {
  const { filters, cleaning } = result.receipt;
  const known = filters.map((f) => f.patients_left).filter((n) => typeof n === 'number');
  const widest = Math.max(...known);
  const subjects = [...new Set(cleaning.map((line) => line.records))];
  return (
    <>
      <ol className="space-y-4 text-sm">
        {filters.map(({ patients_left: left }, i) => (
          <li key={i}>
            <div className="flex justify-between gap-4">
              <span>{labels[i]}</span>
              <b className="tabular-nums">{typeof left === 'number' ? show(left) : 'Hidden'}</b>
            </div>
            <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-accent-soft">
              {typeof left === 'number' && <div className="bar-fill h-full rounded-full bg-accent" style={{ width: `${(100 * left) / widest}%` }} />}
            </div>
          </li>
        ))}
      </ol>
      {known.length < filters.length && <p className="mt-3 text-sm text-mut">Hidden steps would reveal a group of fewer than 10.</p>}
      <p className="mt-6 flex items-baseline justify-between border-t border-dashed border-mut pt-4 font-semibold">
        Patients <b data-testid="count" className="text-5xl tabular-nums text-accent-deep">{show(result.count)}</b>
      </p>
      {subjects.length > 0 && (
        <details className="mt-5 text-sm">
          <summary className="cursor-pointer font-medium text-accent-deep">Cleaning that touched these records</summary>
          {subjects.map((subject) => (
            <dl key={subject} className="mt-3">
              <dt className="font-semibold">{capital(names[subject] ?? subject)}</dt>
              {cleaning.filter((line) => line.records === subject).map((line) => (
                <dd key={line.rule} className="mt-1 flex justify-between gap-4">
                  <span>{capital(line.rule)}</span><span className="whitespace-nowrap tabular-nums text-mut">{show(line.rows)} rows</span>
                </dd>
              ))}
            </dl>
          ))}
        </details>
      )}
    </>
  );
}

import { Plus } from 'lucide-react';
import { type FormEvent, useEffect, useRef, useState } from 'react';
import { countPatients } from '../api.ts';
import { EXAMPLES, newCondition, readQuestion } from '../question.ts';
import type { Condition, Kind, Question } from '../types.ts';
import Card from './Card.tsx';
import ConceptPicker from './ConceptPicker.tsx';
import ConditionRow from './ConditionRow.tsx';
import Receipt, { type Answer } from './Receipt.tsx';

const ADD: { type: Kind; label: string }[] = [
  { type: 'diagnosis', label: 'Diagnosis' }, { type: 'drug', label: 'Drug' }, { type: 'lab', label: 'Lab result' },
];

export default function AskPage() {
  const [question, setQuestion] = useState<Question>(EXAMPLES[0].make);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [stale, setStale] = useState(false);
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const turn = useRef(0); // goes up on every edit or request, so late answers are dropped

  function show(next: Question) {
    turn.current++;
    setQuestion(next);
    setStale(true);
    setProblem('');
    setBusy(false);
  }
  const edit = (changes: Partial<Question>) => show({ ...question, ...changes });
  const editCondition = (id: number, changes: Partial<Condition>) =>
    edit({ conditions: question.conditions.map((c) => (c.id === id ? { ...c, ...changes } : c)) });

  async function ask(q: Question) {
    const mine = ++turn.current;
    setProblem('');
    try {
      const { query, labels, names } = readQuestion(q);
      setBusy(true);
      const result = await countPatients(query);
      if (mine !== turn.current) return;
      setAnswer({ result, labels, names });
      setStale(false);
    } catch (error) {
      if (mine === turn.current) setProblem((error as Error).message);
    }
    if (mine === turn.current) setBusy(false);
  }
  // Open with the research question already answered.
  useEffect(() => { void ask(question); }, []);

  function submit(event: FormEvent) {
    event.preventDefault();
    void ask(question);
  }

  return (
    <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_25rem]">
      <form onSubmit={submit} autoComplete="off" className="min-w-0">
        <Card title="Your question" note="Edit the sentence, then count. You never see individual records.">
          <div className="flex flex-wrap items-center gap-2 px-5 py-4 text-sm">
            <span className="mr-1 text-mut">Try</span>
            {EXAMPLES.map(({ label, make, run }) => (
              <button
                key={label} type="button" className="rounded-full border border-line px-3 py-1.5 font-medium text-accent-deep hover:bg-accent-soft"
                onClick={() => { const next = make(); show(next); if (run) void ask(next); }}
              >{label}</button>
            ))}
          </div>

          <div role="group" aria-label="Who to count" className="flex flex-wrap items-center gap-2.5 border-t border-line px-5 py-4 text-sm">
            <label htmlFor="start">Count</label>
            <select
              id="start" className="field" value={question.start}
              onChange={(e) => edit({ start: e.target.value as Question['start'], startCode: null })}
            >
              <option value="">all patients</option>
              <option value="drug">patients who started the drug</option>
              <option value="diagnosis">patients first diagnosed with</option>
            </select>
            {question.start && (
              <>
                <ConceptPicker key={question.start} kind={question.start} value={question.startCode} onChange={(startCode) => edit({ startCode })} />
                <span className="flex items-center gap-2.5">
                  <label htmlFor="min-age">when aged</label>
                  <input id="min-age" type="number" min={0} max={90} placeholder="any" className="field w-20" value={question.minAge} onChange={(e) => edit({ minAge: e.target.value })} />
                  <label htmlFor="max-age">to</label>
                  <input id="max-age" type="number" min={0} max={90} placeholder="any" className="field w-20" value={question.maxAge} onChange={(e) => edit({ maxAge: e.target.value })} />
                </span>
              </>
            )}
          </div>

          {question.conditions.map((c) => (
            <ConditionRow
              key={c.id} condition={c} hasStart={question.start !== ''}
              onChange={(changes) => editCondition(c.id, changes)}
              onRemove={() => edit({ conditions: question.conditions.filter((x) => x.id !== c.id) })}
            />
          ))}

          <div className="flex flex-wrap items-center gap-2 border-t border-line px-5 py-4 text-sm">
            <span className="mr-1 text-mut">Add</span>
            {ADD.map(({ type, label }) => (
              <button
                key={type} type="button" onClick={() => edit({ conditions: [...question.conditions, newCondition(type)] })}
                className="flex items-center gap-1.5 rounded-lg border border-line px-3 py-2 font-medium hover:bg-page"
              ><Plus size={14} aria-hidden /> {label}</button>
            ))}
            <button type="submit" disabled={busy} className="ml-auto rounded-lg bg-accent px-5 py-2.5 font-semibold text-white hover:bg-accent-deep disabled:opacity-60">
              Count patients
            </button>
          </div>
          <p role="alert" className={problem ? 'border-t border-line bg-stop-soft px-5 py-3 text-sm text-stop' : 'sr-only'}>{problem}</p>
        </Card>
      </form>
      <div aria-live="polite" className="min-w-0 xl:sticky xl:top-23">
        {answer && <Receipt answer={answer} stale={stale} />}
      </div>
    </div>
  );
}

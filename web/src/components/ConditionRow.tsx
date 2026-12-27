import { Trash2 } from 'lucide-react';
import { COMPARE, WHEN } from '../question.ts';
import type { Comparison, Concept, Condition, When } from '../types.ts';
import ConceptPicker from './ConceptPicker.tsx';

const VERB = { drug: 'who took', diagnosis: 'who have', lab: 'with a result for' };

interface Props {
  condition: Condition;
  hasStart: boolean;
  onChange: (changes: Partial<Condition>) => void;
  onRemove: () => void;
}

export default function ConditionRow({ condition: c, hasStart, onChange, onRemove }: Props) {
  // Only a test measured in numbers has a unit, and only those can be compared.
  const comparable = c.type === 'lab' && (!c.concept || Boolean(c.concept.unit));
  const pick = (concept: Concept | null) =>
    onChange(concept?.unit ? { concept } : { concept, op: '', value: '' });

  return (
    <div role="group" aria-label={`Condition: ${c.type}`} className="flex flex-wrap items-center gap-2.5 border-t border-line px-5 py-4 text-sm">
      <span>{VERB[c.type]}</span>
      <ConceptPicker kind={c.type} value={c.concept} onChange={pick} autoFocus={!c.concept} />
      {comparable && (
        <select aria-label="Comparison" className="field" value={c.op} onChange={(e) => onChange({ op: e.target.value as Comparison })}>
          {Object.entries(COMPARE).map(([op, label]) => <option key={op} value={op}>{label}</option>)}
        </select>
      )}
      {comparable && c.op && (
        <span className="flex items-center gap-2">
          <input
            type="number" step="any" aria-label="Value" className="field w-24"
            value={c.value} onChange={(e) => onChange({ value: e.target.value })}
          />
          <span className="text-mut">{c.concept?.unit}</span>
        </span>
      )}
      {hasStart && (
        <select aria-label="When" className="field" value={c.when} onChange={(e) => onChange({ when: e.target.value as When })}>
          {Object.entries(WHEN).map(([when, label]) => <option key={when} value={when}>{label}</option>)}
        </select>
      )}
      <button type="button" onClick={onRemove} aria-label={`Remove this ${c.type} condition`} title="Remove" className="ml-auto rounded-lg p-2 text-mut hover:bg-stop-soft hover:text-stop">
        <Trash2 size={16} aria-hidden />
      </button>
    </div>
  );
}

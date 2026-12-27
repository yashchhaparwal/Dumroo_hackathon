import { type KeyboardEvent, useEffect, useId, useRef, useState } from 'react';
import { searchConcepts } from '../api.ts';
import type { Concept, Kind } from '../types.ts';

const PLACEHOLDER = { drug: 'Search drugs', diagnosis: 'Search diagnoses', lab: 'Search lab tests' };
const NOTHING = 'Nothing found. Codes held by fewer than 10 patients are not listed.';

interface Props { kind: Kind; value: Concept | null; onChange: (concept: Concept | null) => void; autoFocus?: boolean }

export default function ConceptPicker({ kind, value, onChange, autoFocus }: Props) {
  const listId = useId();
  const [text, setText] = useState('');
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState<Concept[] | null>(null);
  const [message, setMessage] = useState(NOTHING);
  const [active, setActive] = useState(0);
  const activeRow = useRef<HTMLLIElement>(null);

  useEffect(() => {
    if (!open) return;
    let current = true; // drops a slow reply that arrives after a newer search
    const timer = setTimeout(async () => {
      try {
        const found = await searchConcepts(kind, text.trim());
        if (!current) return;
        setMessage(NOTHING);
        setOptions(found);
      } catch (error) {
        if (!current) return;
        setMessage((error as Error).message);
        setOptions([]);
      }
      setActive(0);
    }, text ? 150 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [open, text, kind]);

  useEffect(() => activeRow.current?.scrollIntoView({ block: 'nearest' }), [active]);

  function show() {
    setText('');
    setOptions(null);
    setOpen(true);
  }
  function choose(concept: Concept) {
    onChange(concept);
    setOpen(false);
  }
  function onKeyDown(event: KeyboardEvent) {
    if (event.key === 'Escape') setOpen(false);
    if (event.key === 'Enter') {
      event.preventDefault();
      if (open && options?.[active]) choose(options[active]);
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!open) show();
      else if (options?.length) {
        setActive((active + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length);
      }
    }
  }

  const listed = open && options !== null;
  return (
    <span className="relative inline-block w-72 max-w-full">
      <input
        type="text" role="combobox" autoComplete="off" autoFocus={autoFocus}
        aria-label={`Search for a ${kind === 'lab' ? 'lab test' : kind}`}
        aria-expanded={listed} aria-controls={listId} aria-autocomplete="list"
        aria-activedescendant={listed && options.length ? `${listId}-${active}` : undefined}
        className="field w-full text-ellipsis"
        // While searching, the current choice stays visible as the hint.
        placeholder={value?.description ?? PLACEHOLDER[kind]}
        value={open ? text : value?.description ?? ''}
        onFocus={show} onClick={() => !open && show()} onBlur={() => setOpen(false)}
        onChange={(event) => { setText(event.target.value); setOpen(true); }}
        onKeyDown={onKeyDown}
      />
      {listed && (
        <ul id={listId} role="listbox" className="absolute left-0 top-full z-20 mt-1 max-h-72 w-96 max-w-[80vw] overflow-auto rounded-lg border border-line bg-white p-1 text-sm shadow-lg">
          {options.map((option, i) => (
            <li
              key={option.code} id={`${listId}-${i}`} role="option" aria-selected={i === active}
              ref={i === active ? activeRow : undefined}
              onMouseDown={(event) => { event.preventDefault(); choose(option); }}
              className="cursor-pointer rounded-md px-3 py-2 hover:bg-page aria-selected:bg-accent-soft"
            >
              {option.description}
              {kind !== 'drug' && <span className="block text-xs text-mut">Code {option.code}</span>}
            </li>
          ))}
          {!options.length && <li className="px-3 py-2 text-mut">{message}</li>}
        </ul>
      )}
    </span>
  );
}

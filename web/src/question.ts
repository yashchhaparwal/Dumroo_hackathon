/** Turns the edited sentence into an API query. No React here, so it can be tested alone. */
import type { Condition, CountQuery, Question } from './types.ts';

export const COMPARE = {
  '': 'at any value', '>': 'above', '>=': 'at or above', '<': 'below', '<=': 'at or below',
} as const;
export const WHEN = {
  any: 'at any time', before_index: 'before that date',
  on_or_after_index: 'on or after that date', after_index: 'after that date',
} as const;

const DIABETES = { code: '44054006', description: 'Diabetes' };
const METFORMIN = { code: 'metformin', description: 'metformin' };
const HBA1C = { code: '4548-4', description: 'Hemoglobin A1c/Hemoglobin.total in Blood', unit: '%' };

let lastId = 0;
export const newCondition = (type: Condition['type'], values: Partial<Condition> = {}): Condition =>
  ({ id: ++lastId, type, concept: null, op: '', value: '', when: 'any', ...values });

const blank: Question = { start: '', startCode: null, minAge: '', maxAge: '', conditions: [] };
export const EXAMPLES: { label: string; make: () => Question; run: boolean }[] = [
  {
    label: 'The research question', run: true,
    make: () => ({
      ...blank, start: 'drug', startCode: METFORMIN, minAge: '18',
      conditions: [
        newCondition('diagnosis', { concept: DIABETES }),
        newCondition('lab', { concept: HBA1C, op: '>', value: '5.7', when: 'after_index' }),
      ],
    }),
  },
  {
    label: 'Singling someone out', run: true,
    make: () => ({ ...blank, conditions: [newCondition('lab', { concept: HBA1C, op: '>', value: '9.5' })] }),
  },
  {
    // Differs from the research question by 2 patients, so it is refused once that is answered.
    label: 'Comparing two counts', run: true,
    make: () => {
      const question = EXAMPLES[0].make();
      question.conditions[1].op = '>=';
      return question;
    },
  },
  { label: 'A blank question', run: false, make: () => blank },
];

export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

function age(text: string): number {
  const years = Number(text);
  if (!Number.isInteger(years) || years < 0 || years > 90) {
    throw new Error('Ages must be whole numbers from 0 to 90.');
  }
  return years;
}

export interface ReadyQuestion {
  query: CountQuery;
  /** A plain label for each filter, in the order the API applies them. */
  labels: string[];
  /** "lab 4548-4" to the test's name, for the cleaning notes. */
  names: Record<string, string>;
}

/** Throws an Error with a message for the person when something is missing. */
export function readQuestion(q: Question): ReadyQuestion {
  const query: CountQuery = { criteria: [] };
  const labels: string[] = [];
  const names: Record<string, string> = {};

  if (q.start) {
    if (!q.startCode) throw new Error(`Choose a ${q.start} from the list after “Count”.`);
    query.index = { type: q.start, code: q.startCode.code };
    names[`${q.start} ${q.startCode.code}`] = q.startCode.description;
    labels.push(`${q.start === 'drug' ? 'Started' : 'Diagnosed with'} ${q.startCode.description}`);
    if (q.minAge !== '') {
      query.min_age_at_index = age(q.minAge);
      labels.push(`Aged ${q.minAge} or over at the time`);
    }
    if (q.maxAge !== '') {
      query.max_age_at_index = age(q.maxAge);
      labels.push(`Aged ${q.maxAge} or under at the time`);
    }
    if (q.minAge !== '' && q.maxAge !== '' && Number(q.minAge) > Number(q.maxAge)) {
      throw new Error('The first age must not be higher than the second.');
    }
  }
  for (const c of q.conditions) {
    if (!c.concept) {
      throw new Error(`Choose a ${c.type === 'lab' ? 'lab test' : c.type} from the list, or remove that line.`);
    }
    const when = q.start ? c.when : 'any';
    const criterion: CountQuery['criteria'][number] = { type: c.type, code: c.concept.code, when };
    let label = c.concept.description;
    if (c.op) {
      if (c.value === '') throw new Error('Enter a number for the lab result.');
      criterion.op = c.op;
      criterion.value = Number(c.value);
      label += ` ${COMPARE[c.op]} ${c.value} ${c.concept.unit ?? ''}`.trimEnd();
    }
    if (when !== 'any') label += `, ${WHEN[when]}`;
    query.criteria.push(criterion);
    names[`${c.type} ${c.concept.code}`] = c.concept.description;
    labels.push(capital(label));
  }
  if (!labels.length) throw new Error('Add at least one diagnosis, drug or lab result.');
  return { query, labels, names };
}

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { EXAMPLES, newCondition, readQuestion } from './question.ts';

const research = EXAMPLES[0].make;
const blank = EXAMPLES[3].make;

test('the page and the command line ask the same research question', () => {
  const file = JSON.parse(readFileSync(new URL('../../queries/research_question.json', import.meta.url), 'utf8'));
  file.criteria[0].when = 'any'; // the API's default, which the file leaves out
  assert.deepEqual(readQuestion(research()).query, file);
});

test('there is one label for each filter', () => {
  assert.equal(readQuestion(research()).labels.length, 4);
});

test('before and after are dropped when there is no starting event', () => {
  const q = { ...research(), start: '' as const };
  assert.ok(readQuestion(q).query.criteria.every((c) => c.when === 'any'));
});

test('incomplete questions explain what is missing', () => {
  assert.throws(() => readQuestion(blank()), /at least one/);
  assert.throws(() => readQuestion({ ...blank(), start: 'drug' }), /Choose a drug/);
  assert.throws(() => readQuestion({ ...blank(), conditions: [newCondition('lab')] }), /lab test/);
  assert.throws(() => readQuestion({ ...research(), minAge: '60', maxAge: '40' }), /first age/);
  assert.throws(() => readQuestion({ ...research(), minAge: '1.5' }), /whole numbers/);
  const lab = newCondition('lab', { concept: { code: 'x', description: 'x', unit: '%' }, op: '>' });
  assert.throws(() => readQuestion({ ...blank(), conditions: [lab] }), /Enter a number/);
});

import { useEffect, useState } from 'react';
import { getReport } from '../api.ts';
import { capital } from '../question.ts';
import type { Report } from '../types.ts';
import Card from './Card.tsx';

export default function DataPage() {
  const [report, setReport] = useState<Report | null>(null);
  const [problem, setProblem] = useState('');
  useEffect(() => { getReport().then(setReport, (error: Error) => setProblem(error.message)); }, []);
  if (problem) return <p role="alert" className="rounded-xl bg-stop-soft p-5 text-stop">{problem}</p>;
  if (!report) return <p className="text-mut">Loading…</p>;

  const files = Object.entries(report.files);
  const total = (key: 'rows_in' | 'removed') => files.reduce((sum, [, f]) => sum + f[key], 0);
  const { privacy } = report;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Patients" value={report.files.patients.kept} note="in the private dataset" />
        <Stat label="Rows read" value={total('rows_in')} note={`from ${files.length} files`} />
        <Stat label="Rows removed" value={total('removed')} note="each logged with a reason" />
        <Stat label="Identifiers found" value={privacy.identifiers_found} note={`in ${privacy.text_columns_checked} text columns searched`} good={privacy.identifiers_found === 0} />
      </div>
      <Card title="Rows in and out" note="Every row that came in was either kept or logged with a reason.">
        <Table headings={['File', 'Rows in', 'Kept', 'Removed']} rows={files.map(([name, f]) => [name, f.rows_in, f.kept, f.removed])} />
      </Card>
      <Card title="Rows removed">
        <Table headings={['File', 'Reason', 'Rows']} rows={report.removed.map((r) => [r.file, r.meaning, r.rows])} />
      </Card>
      <Card title="Rows changed or flagged, but kept">
        <Table headings={['File', 'Rule', 'Rows']} rows={report.changed_or_flagged.map((r) => [r.file, r.rule, r.rows])} />
      </Card>
      <Card title="Privacy check">
        <p className="p-5 text-sm">
          The finished dataset was searched for real IDs, addresses and full names.{' '}
          {privacy.dates_shifted ? 'Each patient’s dates were moved by their own hidden number of days.' : 'Dates were not shifted in this dataset.'}
        </p>
      </Card>
    </div>
  );
}

function Stat({ label, value, note, good }: { label: string; value: number; note: string; good?: boolean }) {
  return (
    <div className={`rounded-xl border p-5 shadow-xs ${good ? 'border-ok/25 bg-ok-soft' : 'border-line bg-white'}`}>
      <p className="text-sm font-medium text-mut">{label}</p>
      <p className={`mt-1 text-2xl font-bold tabular-nums ${good ? 'text-ok' : ''}`}>{value.toLocaleString('en')}</p>
      <p className="mt-1 text-xs text-mut">{note}</p>
    </div>
  );
}

function Table({ headings, rows }: { headings: string[]; rows: (string | number)[][] }) {
  if (!rows.length) return <p className="p-5 text-sm text-mut">None.</p>;
  const align = (value: string | number) => (typeof value === 'number' ? 'text-right tabular-nums' : 'text-left');
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead className="bg-page text-mut">
          <tr>{headings.map((h, i) => <th key={h} scope="col" className={`px-5 py-2.5 font-medium ${align(rows[0][i])}`}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-line">
              {row.map((v, j) => <td key={j} className={`px-5 py-3 ${align(v)}`}>{typeof v === 'number' ? v.toLocaleString('en') : capital(v)}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

import { useEffect, useState } from 'react';
import { getReport } from './api.ts';
import AskPage from './components/AskPage.tsx';
import DataPage from './components/DataPage.tsx';
import Layout, { type View } from './components/Layout.tsx';

export default function App() {
  const [view, setView] = useState<View>('ask');
  const [demo, setDemo] = useState(false);
  // If this fails, the pages show their own message.
  useEffect(() => { getReport().then((report) => setDemo(report.demo), () => undefined); }, []);
  return (
    <Layout view={view} demo={demo} onChange={setView}>
      {/* Kept mounted, so a half-built question survives a look at the other page. */}
      <div hidden={view !== 'ask'}><AskPage /></div>
      {view === 'data' && <DataPage />}
    </Layout>
  );
}

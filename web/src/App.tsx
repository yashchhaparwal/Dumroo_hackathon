import { useState } from 'react';
import AskPage from './components/AskPage.tsx';
import DataPage from './components/DataPage.tsx';
import Layout, { type View } from './components/Layout.tsx';

export default function App() {
  const [view, setView] = useState<View>('ask');
  return (
    <Layout view={view} onChange={setView}>
      {/* Kept mounted, so a half-built question survives a look at the other page. */}
      <div hidden={view !== 'ask'}><AskPage /></div>
      {view === 'data' && <DataPage />}
    </Layout>
  );
}

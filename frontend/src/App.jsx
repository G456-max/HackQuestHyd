import { useEffect, useState } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import MemoryInspector from './components/MemoryInspector';
import Navbar from './components/Navbar';
import Sidebar from './components/Sidebar';
import Deployments from './pages/Deployments';
import IncidentDetail from './pages/IncidentDetail';
import Incidents from './pages/Incidents';
import Insights from './pages/Insights';
import Overview from './pages/Overview';
import { fetchMemoryStats } from './services/api';

export default function App() {
  const [memoryEnabled, setMemoryEnabled] = useState(true);
  const [memoryStats, setMemoryStats] = useState(null);
  const [inspectorData, setInspectorData] = useState(null);
  const [savedToast, setSavedToast] = useState('');

  const refreshStats = () => {
    fetchMemoryStats()
      .then(setMemoryStats)
      .catch(() => {});
  };

  useEffect(() => {
    refreshStats();
  }, []);

  const handleSavedToast = (msg) => {
    setSavedToast(msg);
    refreshStats();
    setTimeout(() => setSavedToast(''), 9000);
  };

  return (
    <BrowserRouter>
      <div className="min-h-screen bg-slate-950 text-slate-100 flex">
        <Sidebar />
        <div className="flex-1 flex flex-col min-w-0">
          <Navbar
            memoryStats={memoryStats}
            memoryEnabled={memoryEnabled}
            onToggleMemory={setMemoryEnabled}
          />
          <div className="flex-1 flex min-h-0">
            <main className="flex-1 p-6 overflow-y-auto min-w-0">
              <Routes>
                <Route path="/" element={<Overview />} />
                <Route
                  path="/deployments"
                  element={
                    <Deployments
                      memoryEnabled={memoryEnabled}
                      onUpdateInspector={setInspectorData}
                    />
                  }
                />
                <Route
                  path="/incidents"
                  element={
                    <Incidents
                      memoryEnabled={memoryEnabled}
                      onUpdateInspector={setInspectorData}
                    />
                  }
                />
                <Route
                  path="/incidents/:id"
                  element={<IncidentDetail onSavedToast={handleSavedToast} />}
                />
                <Route
                  path="/insights"
                  element={
                    <Insights
                      onUpdateInspector={setInspectorData}
                      onRefreshStats={refreshStats}
                    />
                  }
                />
              </Routes>
            </main>
            <MemoryInspector inspectorData={inspectorData} savedToast={savedToast} />
          </div>
        </div>
      </div>
    </BrowserRouter>
  );
}

import { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import Layout from './components/Layout'
import { Loading } from './components/ui'
import { apiIsUp } from './lib/api'
import { AuthProvider } from './lib/auth'
import { useAuth } from './lib/authContext'
import Architecture from './pages/Architecture'
import Copilot from './pages/Copilot'
import DataExplorer from './pages/DataExplorer'
import Evaluations from './pages/Evaluations'
import Login from './pages/Login'
import Overview from './pages/Overview'
import Review from './pages/Review'
import Stopped from './pages/Stopped'
import TestLab from './pages/TestLab'
import Trace from './pages/Trace'

function Authed() {
  const { me } = useAuth()
  if (!me) return <Login />
  const staff = me.role !== 'claimant'
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Overview />} />
        <Route path="copilot" element={<Copilot />} />
        <Route path="trace" element={<Trace />} />
        <Route path="trace/:runId" element={<Trace />} />
        <Route path="data" element={<DataExplorer />} />
        {staff && <Route path="test-lab" element={<TestLab />} />}
        {staff && <Route path="review" element={<Review />} />}
        <Route path="evals" element={<Evaluations />} />
        <Route path="architecture" element={<Architecture />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  const [up, setUp] = useState<boolean | null>(null)
  useEffect(() => { void apiIsUp().then(setUp) }, [])
  const check = useCallback(() => { setUp(null); void apiIsUp().then(setUp) }, [])
  if (up === null) return <div className="grid min-h-screen place-items-center"><Loading label="Connecting" /></div>
  if (!up) return <Stopped onRetry={check} />
  return (
    <BrowserRouter>
      <AuthProvider><Authed /></AuthProvider>
    </BrowserRouter>
  )
}

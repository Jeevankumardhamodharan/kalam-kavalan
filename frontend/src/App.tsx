import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { useAppStore } from './store'
import { Layout } from './components/Layout'
import { LoginPage } from './pages/LoginPage'
import { CommandCentre } from './pages/CommandCentre'
import { LivePatrol } from './pages/LivePatrol'
import { EventIntelligence } from './pages/EventIntelligence'
import { ThreatForecasting } from './pages/ThreatForecasting'
import { ThreatIntelligence } from './pages/ThreatIntelligence'
import { CampaignIntelligence } from './pages/CampaignIntelligence'
import { GeospatialIntelligence } from './pages/GeospatialIntelligence'
import { AgentCentre } from './pages/AgentCentre'
import { EvidenceManagement } from './pages/EvidenceManagement'
import { OfficerReview } from './pages/OfficerReview'
import { IntelligenceReports } from './pages/IntelligenceReports'
import { PublicAwareness } from './pages/PublicAwareness'
import { CopilotPage } from './pages/CopilotPage'
import { SystemSettings } from './pages/SystemSettings'
import { AuditLogs } from './pages/AuditLogs'

const Protected: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const token = useAppStore((s) => s.token)
  if (!token) return <Navigate to="/login" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/"
          element={
            <Protected>
              <Layout />
            </Protected>
          }
        >
          <Route index element={<CommandCentre />} />
          <Route path="patrol" element={<LivePatrol />} />
          <Route path="events" element={<EventIntelligence />} />
          <Route path="forecasting" element={<ThreatForecasting />} />
          <Route path="threats" element={<ThreatIntelligence />} />
          <Route path="campaigns" element={<CampaignIntelligence />} />
          <Route path="geospatial" element={<GeospatialIntelligence />} />
          <Route path="agents" element={<AgentCentre />} />
          <Route path="evidence" element={<EvidenceManagement />} />
          <Route path="review" element={<OfficerReview />} />
          <Route path="reports" element={<IntelligenceReports />} />
          <Route path="awareness" element={<PublicAwareness />} />
          <Route path="copilot" element={<CopilotPage />} />
          <Route path="settings" element={<SystemSettings />} />
          <Route path="audit" element={<AuditLogs />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

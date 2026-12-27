import React, { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import { apiFetch } from '../api'
import { ErrorPanel, LoadingSkeleton, RiskBadge } from '../components/Shared'

// Verified approximate district centroid coordinates across Tamil Nadu
const TN_COORDS: Record<string, [number, number]> = {
  Chennai: [13.0827, 80.2707],
  Coimbatore: [11.0168, 76.9558],
  Madurai: [9.9252, 78.1198],
  Tiruchirappalli: [10.7905, 78.7047],
  Salem: [11.6643, 78.1460],
  Tirunelveli: [8.7139, 77.7567],
  Erode: [11.3410, 77.7172],
  Vellore: [12.9165, 79.1325],
  Thoothukudi: [8.7642, 78.1348],
  Thanjavur: [10.7870, 79.1378],
  Dindigul: [10.3673, 77.9803],
  Kanchipuram: [12.8342, 79.7036],
  Cuddalore: [11.7480, 79.7714],
  Kanniyakumari: [8.0883, 77.5385],
  Tiruppur: [11.1085, 77.3411],
  Chengalpattu: [12.6819, 79.9888],
  Nagapattinam: [10.7672, 79.8449],
  Karur: [10.9601, 78.0766],
  Namakkal: [11.2189, 78.1674],
  Nilgiris: [11.4102, 76.6950],
}

export const GeospatialIntelligence: React.FC = () => {
  const [category, setCategory] = useState('')
  const [selectedDist, setSelectedDist] = useState<any | null>(null)
  const mapEl = useRef<HTMLDivElement>(null)
  const mapInstance = useRef<L.Map | null>(null)
  const layerGroup = useRef<L.LayerGroup | null>(null)

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['geospatial', category],
    queryFn: () => apiFetch(`/geospatial${category ? `?category=${encodeURIComponent(category)}` : ''}`),
  })

  useEffect(() => {
    if (!mapEl.current || mapInstance.current) return
    const map = L.map(mapEl.current, { center: [10.85, 78.6], zoom: 7 })
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      attribution: '&copy; OpenStreetMap &copy; CARTO',
      maxZoom: 18,
    }).addTo(map)
    layerGroup.current = L.layerGroup().addTo(map)
    mapInstance.current = map
    return () => {
      map.remove()
      mapInstance.current = null
    }
  }, [])

  useEffect(() => {
    const group = layerGroup.current
    if (!group || !data?.districts) return
    group.clearLayers()
    data.districts.forEach((d: any) => {
      const coords = TN_COORDS[d.district]
      if (!coords) return
      const color = d.avg_risk >= 60 ? '#EF4444' : d.avg_risk >= 35 ? '#F59E0B' : '#14B8A6'
      const radius = Math.max(8, Math.min(28, 7 + d.threats * 1.8))
      const circle = L.circleMarker(coords, {
        radius,
        color,
        fillColor: color,
        fillOpacity: 0.45,
        weight: 2,
      })
      circle.bindPopup(
        `<div style="font-size:11px"><strong>${d.district}</strong><br/>Total records: ${d.total}<br/>Flagged threats: ${d.threats}<br/>Avg risk: ${d.avg_risk}/100</div>`
      )
      circle.on('click', () => setSelectedDist(d))
      circle.addTo(group)
    })
  }, [data])

  if (isLoading) return <LoadingSkeleton rows={6} />
  if (error) return <ErrorPanel message={(error as Error).message} onRetry={() => refetch()} />

  const districts = data?.districts || []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold">Geospatial Intelligence — Tamil Nadu Districts</h1>
          <p className="text-xs text-kk-muted">{data?.disclaimer}</p>
        </div>
        <select value={category} onChange={(e) => setCategory(e.target.value)} className="kk-input w-52">
          <option value="">All Fraud Categories</option>
          <option value="Fake Gift Offer">Fake Gift Offer</option>
          <option value="Unauthorized Fee">Unauthorized Fee</option>
          <option value="Fake Relief Fund">Fake Relief Fund</option>
          <option value="Fake Benefit Claim">Fake Benefit Claim</option>
          <option value="Fake Admission Seat">Fake Admission Seat</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="kk-card overflow-hidden lg:col-span-2">
          <div ref={mapEl} className="h-[480px] w-full" />
        </div>

        <div className="kk-card space-y-3 p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wide">
            {selectedDist ? `${selectedDist.district} — District Intelligence` : 'Select a District Marker'}
          </h2>
          {selectedDist ? (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
                  <div className="text-[10px] text-kk-muted">Total Records</div>
                  <div className="font-mono text-lg font-bold">{selectedDist.total}</div>
                </div>
                <div className="rounded border border-kk-border bg-kk-panelAlt p-2.5">
                  <div className="text-[10px] text-kk-muted">Flagged Threats</div>
                  <div className="font-mono text-lg font-bold text-red-400">{selectedDist.threats}</div>
                </div>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-kk-muted">Average Risk Score</span>
                <RiskBadge level={selectedDist.avg_risk >= 60 ? 'High' : 'Moderate'} score={selectedDist.avg_risk} />
              </div>
              <div>
                <div className="mb-1 text-[10px] font-semibold uppercase text-kk-muted">Top Category</div>
                <span className="rounded border border-kk-border bg-kk-panelAlt px-2 py-1 text-[11px]">
                  {selectedDist.top_category}
                </span>
              </div>
              <div>
                <div className="mb-1 text-[10px] font-semibold uppercase text-kk-muted">Associated Public Events</div>
                <div className="space-y-1">
                  {(selectedDist.events || []).map((e: any) => (
                    <div key={e.event_code} className="flex items-center justify-between rounded border border-kk-border bg-kk-panelAlt px-2 py-1 text-[11px]">
                      <span className="truncate pr-2">{e.name}</span>
                      <RiskBadge level={e.priority} />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-1.5">
              {districts.slice(0, 10).map((d: any) => (
                <button
                  key={d.district}
                  onClick={() => setSelectedDist(d)}
                  className="flex w-full items-center justify-between rounded border border-kk-border bg-kk-panelAlt px-2.5 py-2 text-left text-xs hover:border-kk-accent"
                >
                  <span>{d.district}</span>
                  <span className="font-mono text-[11px] text-red-400">{d.threats} threats</span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

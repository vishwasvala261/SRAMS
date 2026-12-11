import React, { useMemo } from 'react';
import L from 'leaflet';
import { CircleMarker, GeoJSON, Popup } from 'react-leaflet';
import { CONDITION_COLORS } from '../core/constants.ts';

export default function RoadSegmentLayer({
  selectedSegmentFeature,
  highlightedCorridor,
  selectedRegionFeature,
  reports = [],
  showReports = true,
}) {
  const corridorFeaturesCount = highlightedCorridor?.features?.length || 0;
  const corridorKey = highlightedCorridor?.features?.[0]?.id || 'none';
  const vectorCanvasRenderer = useMemo(
    () => (typeof window !== 'undefined' && typeof L?.canvas === 'function' ? L.canvas({ padding: 0.45 }) : undefined),
    []
  );

  return (
    <>
      {selectedRegionFeature?.geometry && (
        <GeoJSON
          key={`region-${selectedRegionFeature.region_id}`}
          renderer={vectorCanvasRenderer}
          data={{
            type: 'Feature',
            geometry: selectedRegionFeature.geometry,
            properties: selectedRegionFeature,
          }}
          style={{
            color: selectedRegionFeature.boundary_status === 'provider_unverified' ? '#64748b' : '#0f2942',
            weight: selectedRegionFeature.boundary_status === 'provider_unverified' ? 2 : 2.5,
            dashArray: selectedRegionFeature.boundary_status === 'provider_unverified' ? '6 5' : undefined,
            fillColor: selectedRegionFeature.boundary_status === 'provider_unverified' ? '#94a3b8' : '#2a7b76',
            fillOpacity: selectedRegionFeature.boundary_status === 'provider_unverified' ? 0.025 : 0.06,
          }}
        />
      )}

      {corridorFeaturesCount > 0 && (
        <GeoJSON
          key={`corridor-${corridorKey}-${corridorFeaturesCount}`}
          renderer={vectorCanvasRenderer}
          data={highlightedCorridor}
          style={() => ({
            color: '#0284c7',
            weight: 7,
            opacity: 0.68,
          })}
        />
      )}

      {selectedSegmentFeature?.geometry && (
        <GeoJSON
          key={`seg-${selectedSegmentFeature.id}-${selectedSegmentFeature.properties?.condition}`}
          renderer={vectorCanvasRenderer}
          data={selectedSegmentFeature}
          style={() => {
            const cond = selectedSegmentFeature.properties?.condition || 'grey';
            return {
              color: CONDITION_COLORS[cond] || '#0f2942',
              weight: 6,
              opacity: 0.95,
            };
          }}
        />
      )}

      {showReports &&
        reports.map((rep) => (
          <CircleMarker
            key={rep.report_id}
            center={[rep.latitude, rep.longitude]}
            radius={6}
            pathOptions={{
              color: '#0f2942',
              weight: 2,
              fillColor: '#2a7b76',
              fillOpacity: 0.9,
            }}
          >
            <Popup>
              <div className="gis-popup">
                <strong>Citizen Report</strong>
                <div>Status: {rep.matching_status}</div>
                <div>Privacy: {rep.privacy_status}</div>
                <div>Submitted: {new Date(rep.submitted_at).toLocaleString()}</div>
              </div>
            </Popup>
          </CircleMarker>
        ))}
    </>
  );
}

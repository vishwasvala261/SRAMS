import React from 'react';
import { GeoJSON } from 'react-leaflet';

export function ActiveCoverageLayer({ activeRegions = [], visible = true }) {
  if (!visible || !Array.isArray(activeRegions) || activeRegions.length === 0) {
    return null;
  }

  return (
    <>
      {activeRegions
        .filter((reg) => reg?.geometry)
        .map((reg) => (
          <GeoJSON
            key={`coverage-${reg.region_id}`}
            interactive={false}
            data={{
              type: 'Feature',
              id: reg.region_id,
              geometry: reg.geometry,
              properties: {
                region_id: reg.region_id,
                region_name: reg.region_name,
                coverage_status: reg.coverage_status,
              },
            }}
            style={{
              color: '#15803d',
              weight: 2.5,
              opacity: 0.9,
              dashArray: '6 4',
              fillColor: '#15803d',
              fillOpacity: 0.04,
            }}
          />
        ))}
    </>
  );
}

export default ActiveCoverageLayer;

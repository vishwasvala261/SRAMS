import React from 'react';
import ReactDOM from 'react-dom/client';
import '../../../dist-lib/srams-gis.css';
import { SramsGisWorkspace } from '../../../dist-lib/react.js';
import { createGisClient, INDIA_CENTER, INDIA_INITIAL_ZOOM } from '../../../dist-lib/core.js';

export function ExternalHostPortal({ apiBaseUrl = '/api/v1' }) {
  const customClient = React.useMemo(
    () =>
      createGisClient({
        baseUrl: apiBaseUrl,
        getAuthToken: () => '',
        validateContracts: true,
      }),
    [apiBaseUrl]
  );

  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', padding: '1rem' }}>
      <h1>Municipal Portal Host App (srams-gis Library Consumer)</h1>
      <SramsGisWorkspace
        gisClient={customClient}
        tileEnv={{ VITE_GIS_TILE_PROVIDER: 'osm', VITE_GIS_TILE_MAX_ZOOM: '19' }}
        initialCenter={INDIA_CENTER}
        initialZoom={INDIA_INITIAL_ZOOM}
        layers={{ showBoundaries: false, showReports: true }}
        theme={{
          primaryColor: '#0F172A',
          accentColor: '#0284C7',
          surfaceColor: '#FFFFFF',
          pageBackground: '#F8FAFC',
        }}
        enableCitizenReporting={true}
      />
    </main>
  );
}

if (typeof document !== 'undefined') {
  const rootEl = document.getElementById('root');
  if (rootEl) {
    ReactDOM.createRoot(rootEl).render(
      <React.StrictMode>
        <ExternalHostPortal />
      </React.StrictMode>
    );
  }
}

import React, { useEffect, useState } from 'react';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import { useEngineerAuth } from '../../context/EngineerAuthContext.jsx';
import { getActiveEngineerCsrfToken } from '../../services/engineerAuthService.js';
import '../../../srams-gis/react/styles.css';
import { SramsGisWorkspace } from '../../../srams-gis/react/index.js';

const MODULE_META = {
  'road-assessment': {
    activeItemId: 'assessment',
    title: 'Road Condition & Damage Assessment GIS',
    subtitle: 'Inspect jurisdiction road segments, review AI & citizen damage alerts, and record verified condition ratings.',
  },
  'inspection-reports': {
    activeItemId: 'reports',
    title: 'GIS Inspection Evidence & Assessments',
    subtitle: 'Explore road segments, inspect photographic evidence, and log segment condition updates.',
  },
  'citizen-complaints': {
    activeItemId: 'complaints',
    title: 'Citizen Geotagged Complaints & Road Alerts',
    subtitle: 'Review geotagged pothole/crack reports matched to road segments in your municipal jurisdiction.',
  },
  'maintenance-tracking': {
    activeItemId: 'maintenance',
    title: 'Road Maintenance Execution & Tracking',
    subtitle: 'Update work-order statuses (scheduled, in progress, completed) and attach verified field evidence.',
  },
};

export default function EngineerGisWorkspacePage({ moduleId = 'road-assessment' }) {
  const { engineer } = useEngineerAuth();
  const [gisPrincipal, setGisPrincipal] = useState(null);
  const meta = MODULE_META[moduleId] || MODULE_META['road-assessment'];

  useEffect(() => {
    let active = true;
    fetch('/api/v1/gis/principal', {
      method: 'GET',
      credentials: 'include',
      headers: { Accept: 'application/json' },
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((body) => {
        if (active && body?.success && body?.data?.principal) {
          setGisPrincipal(body.data.principal);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [engineer?.engineer_id]);

  return (
    <EngineerPortalShell
      activeItemId={meta.activeItemId}
      title={meta.title}
      subtitle={meta.subtitle}
    >
      <div className="srams-workspace-card" style={{ padding: '1rem' }}>
        <SramsGisWorkspace
          apiBaseUrl="/api/v1"
          credentials="include"
          getCsrfToken={getActiveEngineerCsrfToken}
          authPrincipal={gisPrincipal}
          enableCitizenReporting={false}
          showOverviewStrip={true}
        />
      </div>
    </EngineerPortalShell>
  );
}

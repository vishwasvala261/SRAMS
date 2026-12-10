import React, { useCallback, useEffect, useState } from 'react';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import InspectionDetailReport from '../../components/inspections/InspectionDetailReport.jsx';
import { fetchEngineerInspection } from '../../services/inspectionService.js';
import { useRouter } from '../../router.jsx';
import { getInspectionReturnPath } from '../../utils/inspectionNavigation.js';

export default function EngineerInspectionDetail({ inspectionId }) {
  const { navigate } = useRouter();

  const [inspection, setInspection] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadInspection = useCallback(async () => {
    if (!inspectionId) return;
    setLoading(true);
    setError('');
    try {
      const record = await fetchEngineerInspection(inspectionId);
      setInspection(record);
    } catch (err) {
      setInspection(null);
      setError(err?.message || 'Unable to load inspection details right now.');
    } finally {
      setLoading(false);
    }
  }, [inspectionId]);

  useEffect(() => {
    loadInspection();
  }, [loadInspection]);

  const handleBack = () => {
    navigate(getInspectionReturnPath('engineer', '/engineer/inspections'));
  };

  return (
    <EngineerPortalShell
      activeItemId="my-inspections"
      title="Inspection Report Details"
      subtitle="Complete field inspection report, uploaded photographs, and assessment summary."
    >
      <InspectionDetailReport
        inspection={inspection}
        loading={loading}
        error={error}
        backLabel="Back to My Inspections"
        onBack={handleBack}
        onRetry={loadInspection}
      />
    </EngineerPortalShell>
  );
}

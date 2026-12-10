import React from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import { useRouter } from '../../router.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';

const MODULE_META = {
  'my-inspections': {
    title: 'My Inspections',
    subtitle: 'View and track road inspections assigned to you.',
    icon: 'clipboard',
    emptyTitle: 'No inspections assigned yet',
    emptyDesc:
      'Assigned road inspections for your department will appear here once scheduled.'
  },
  'road-assessment': {
    title: 'Road Condition Assessment',
    subtitle: 'Conduct structured road surface evaluations and field assessments.',
    icon: 'road',
    emptyTitle: 'No active road assessments',
    emptyDesc:
      'Road condition assessment workflows and field survey tools will appear here.'
  },
  'inspection-reports': {
    title: 'Inspection Reports',
    subtitle: 'Review submitted field inspection reports and verification records.',
    icon: 'file-text',
    emptyTitle: 'No inspection reports available',
    emptyDesc:
      'Completed inspection reports submitted under your account will be listed here.'
  },
  'citizen-complaints': {
    title: 'Citizen Complaints Around Me',
    subtitle: 'Discover citizen-reported road issues within your operational area.',
    icon: 'complaints',
    emptyTitle: 'No citizen complaints available',
    emptyDesc:
      'Citizen-reported road issues relevant to your surrounding area will appear here once submitted.'
  },
  'maintenance-tracking': {
    title: 'Maintenance Tracking',
    subtitle: 'Monitor assigned road repair tasks and maintenance progress.',
    icon: 'maintenance',
    emptyTitle: 'No maintenance tasks assigned',
    emptyDesc:
      'Road maintenance works assigned to your department will be tracked in this workspace.'
  },
  notifications: {
    title: 'Notifications',
    subtitle: 'Department instructions, assignments, and operational alerts.',
    icon: 'bell',
    emptyTitle: 'No notifications available',
    emptyDesc:
      'Alerts regarding new inspections, departmental instructions, and report updates will appear here.'
  }
};

export default function EngineerModulePlaceholder({ moduleId }) {
  const { navigate } = useRouter();
  const config = MODULE_META[moduleId] || MODULE_META['my-inspections'];

  return (
    <EngineerPortalShell
      activeItemId={moduleId}
      title={config.title}
      subtitle={config.subtitle}
    >
      <section
        className="srams-workspace-card srams-eng-module-card"
        aria-labelledby="eng-module-empty-title"
        data-testid={`eng-module-${moduleId}`}
      >
        <div className="srams-workspace-header">
          <h2 className="srams-workspace-title">{config.title}</h2>
        </div>

        <div className="srams-eng-module-empty">
          <div className="srams-eng-module-icon" aria-hidden="true">
            <AdminUiIcon name={config.icon} size={26} />
          </div>
          <h3 id="eng-module-empty-title" className="srams-eng-module-empty-title">
            {config.emptyTitle}
          </h3>
          <p className="srams-eng-module-empty-desc">{config.emptyDesc}</p>
          <button
            type="button"
            className="btn btn-outline btn-sm mt-2"
            onClick={() => navigate('/engineer/dashboard')}
          >
            <AdminUiIcon name="arrow-left" size={16} />
            <span>Back to Home</span>
          </button>
        </div>
      </section>
    </EngineerPortalShell>
  );
}

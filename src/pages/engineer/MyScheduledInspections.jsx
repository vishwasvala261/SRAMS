import React, { useCallback, useEffect, useState } from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import { useRouter } from '../../router.jsx';
import {
  listEngineerAssignments,
  startEngineerAssignment
} from '../../services/assignmentService.js';
import { saveInspectionReturnPath } from '../../utils/inspectionNavigation.js';

function getDisplayInspectionStatus(assignment) {
  if (assignment?.status === 'Completed') return 'Completed';
  if (assignment?.active_draft_id || assignment?.started_at) return 'In Progress';
  return 'Pending';
}

export default function MyScheduledInspections() {
  const { navigate } = useRouter();
  const [assignments, setAssignments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [startingId, setStartingId] = useState('');

  const loadAssignments = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const items = await listEngineerAssignments();
      setAssignments(items);
    } catch (err) {
      setError(err?.message || 'Unable to load scheduled inspections right now.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAssignments();
  }, [loadAssignments]);

  const handleStartInspection = async (item) => {
    if (!item?.assignment_id || item.status !== 'Pending' || startingId) return;
    setStartingId(item.assignment_id);
    setError('');
    try {
      const started = await startEngineerAssignment(item.assignment_id);
      const query = started.active_draft_id
        ? `?assignment=${encodeURIComponent(started.assignment_id)}&draft=${encodeURIComponent(
            started.active_draft_id
          )}`
        : `?assignment=${encodeURIComponent(started.assignment_id)}`;
      navigate(`/engineer/inspections/form${query}`);
    } catch (err) {
      setError(err?.message || 'Unable to start this inspection right now.');
    } finally {
      setStartingId('');
    }
  };

  return (
    <EngineerPortalShell
      activeItemId="new-inspection"
      title="My Scheduled Inspections"
      subtitle="Scheduled road inspections assigned to you by the Administration Department."
    >
      <div className="srams-insp-list-stack" data-testid="my-scheduled-inspections-page">
        <div className="srams-eng-toolbar srams-asgn-toolbar">
          <div className="srams-eng-toolbar-info">
            <button
              type="button"
              className="srams-insp-back-link"
              onClick={() => navigate('/engineer/inspections/new')}
              data-testid="back-to-new-inspection-btn"
            >
              <AdminUiIcon name="arrow-left" size={15} />
              <span>Back to New Inspection</span>
            </button>
          </div>

          <div className="srams-eng-toolbar-actions">
            <button
              type="button"
              className="btn btn-outline btn-sm"
              onClick={loadAssignments}
              disabled={loading}
              data-testid="refresh-scheduled-inspections-btn"
            >
              Refresh
            </button>
          </div>
        </div>

        <section
          className="srams-workspace-card srams-asgn-card"
          aria-labelledby="my-scheduled-heading"
        >
          <div className="srams-workspace-header">
            <div>
              <h2 id="my-scheduled-heading" className="srams-workspace-title">
                My Scheduled Inspections ({assignments.length})
              </h2>
              <p className="srams-asgn-card-sub">
                Select Start Inspection to launch the prefilled inspection wizard for an eligible assignment.
              </p>
            </div>
          </div>

          {error && (
            <div className="form-alert is-error mb-3" role="alert">
              <AdminUiIcon name="alert" size={18} />
              <span>{error}</span>
            </div>
          )}

          {loading ? (
            <div className="srams-asgn-empty" data-testid="scheduled-assignments-loading">
              <p>Loading your scheduled inspections...</p>
            </div>
          ) : assignments.length === 0 ? (
            <div className="srams-eng-panel-empty" data-testid="scheduled-assignments-empty">
              <div className="srams-map-empty-icon" aria-hidden="true">
                <AdminUiIcon name="clipboard" size={24} />
              </div>
              <p className="srams-map-empty-title">No scheduled inspections assigned</p>
              <p className="srams-map-empty-desc">
                You currently have no scheduled inspections assigned by the Administration Department.
              </p>
              <button
                type="button"
                className="btn btn-teal btn-sm mt-2"
                onClick={() => navigate('/engineer/inspections/form')}
                data-testid="empty-start-independent-btn"
              >
                Start Independent Inspection
              </button>
            </div>
          ) : (
            <div className="table-responsive">
              <table
                className="srams-eng-table srams-asgn-table"
                aria-label="My Scheduled Inspections"
                data-testid="my-scheduled-inspections-table"
              >
                <thead>
                  <tr>
                    <th scope="col">Road ID</th>
                    <th scope="col">Road Name</th>
                    <th scope="col">Location</th>
                    <th scope="col">Inspection Deadline</th>
                    <th scope="col">Inspection Status</th>
                    <th scope="col">Deadline Status</th>
                    <th scope="col">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {assignments.map((item) => {
                    const inspStatus = getDisplayInspectionStatus(item);
                    const isEligible = item.status === 'Pending';
                    const isStarting = startingId === item.assignment_id;
                    const statusCls =
                      inspStatus === 'Completed'
                        ? 'is-completed'
                        : inspStatus === 'In Progress'
                        ? 'is-inprogress'
                        : 'is-pending';
                    const dlClass =
                      item.deadline_status === 'Missed'
                        ? 'is-missed'
                        : item.deadline_status === 'On Time'
                        ? 'is-ontime'
                        : 'is-upcoming';

                    return (
                      <tr
                        key={item.assignment_id}
                        data-testid={`scheduled-row-${item.assignment_id}`}
                      >
                        <td className="srams-eng-nowrap">
                          <strong className="srams-wiz-mono">{item.road_id}</strong>
                          <div className="srams-asgn-subcell">{item.assignment_id}</div>
                        </td>
                        <td className="srams-eng-name-cell">
                          <strong>{item.road_name}</strong>
                        </td>
                        <td>{item.location}</td>
                        <td className="srams-eng-nowrap">{item.deadline_display}</td>
                        <td>
                          <span className={`srams-asgn-status-pill ${statusCls}`}>
                            {inspStatus}
                          </span>
                        </td>
                        <td>
                          <span className={`srams-asgn-deadline-pill ${dlClass}`}>
                            {item.deadline_status}
                          </span>
                        </td>
                        <td className="srams-eng-nowrap">
                          {isEligible ? (
                            <button
                              type="button"
                              className="btn btn-teal btn-sm"
                              disabled={Boolean(startingId)}
                              onClick={() => handleStartInspection(item)}
                              data-testid={`start-scheduled-btn-${item.assignment_id}`}
                            >
                              {isStarting ? 'Starting...' : 'Start Inspection'}
                            </button>
                          ) : item.completed_report_id ? (
                            <div className="srams-asgn-row-actions">
                              <span
                                className="srams-asgn-completed-label"
                                data-testid={`completed-label-${item.assignment_id}`}
                              >
                                Report Submitted
                              </span>
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={() => {
                                  saveInspectionReturnPath('engineer', '/engineer/inspections/scheduled');
                                  navigate(
                                    `/engineer/inspections/${encodeURIComponent(
                                      item.completed_report_id
                                    )}`
                                  );
                                }}
                                data-testid={`scheduled-detail-btn-${item.completed_report_id}`}
                              >
                                Detail
                              </button>
                            </div>
                          ) : (
                            <span
                              className="srams-asgn-completed-label"
                              data-testid={`completed-label-${item.assignment_id}`}
                            >
                              Report Submitted
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </EngineerPortalShell>
  );
}

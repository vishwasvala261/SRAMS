import React, { useCallback, useEffect, useState } from 'react';
import { AdminUiIcon } from '../../components/Icons.jsx';
import EngineerPortalShell from '../../components/engineer/portal/EngineerPortalShell.jsx';
import { getPriorityMeta } from '../../components/engineer/inspections/inspectionOptions.js';
import { listEngineerInspections } from '../../services/inspectionService.js';
import {
  fetchEngineerAssignment,
  listDepartmentPeerEngineers,
  listEngineerAssignments,
  startEngineerAssignment,
  updateEngineerAssignment
} from '../../services/assignmentService.js';
import { useRouter } from '../../router.jsx';
import { saveInspectionReturnPath } from '../../utils/inspectionNavigation.js';

const VALID_ENGINEER_TABS = new Set(['ASSIGNMENTS', 'ALL', 'DRAFT', 'SUBMITTED']);

export default function MyInspections() {
  const { navigate } = useRouter();

  const [assignments, setAssignments] = useState([]);
  const [inspections, setInspections] = useState([]);
  const [peerEngineers, setPeerEngineers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [activeTab, setActiveTab] = useState(() => {
    const param = (new URLSearchParams(window.location.search).get('tab') || '').toUpperCase();
    return VALID_ENGINEER_TABS.has(param) ? param : 'ASSIGNMENTS';
  }); // 'ASSIGNMENTS' | 'ALL' | 'DRAFT' | 'SUBMITTED'
  const [searchQuery, setSearchQuery] = useState(
    () => new URLSearchParams(window.location.search).get('q') || ''
  );
  const [startingId, setStartingId] = useState('');

  // Assignment modal state
  const [selectedAssignment, setSelectedAssignment] = useState(null);
  const [modalLoading, setModalLoading] = useState(false);
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState({
    roadId: '',
    roadName: '',
    location: '',
    deadline: '',
    assignedEngineerId: ''
  });
  const [editErrors, setEditErrors] = useState({});
  const [savingEdit, setSavingEdit] = useState(false);
  const [modalBanner, setModalBanner] = useState({ type: '', text: '' });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [asgnItems, reportItems, peers] = await Promise.all([
        listEngineerAssignments(),
        listEngineerInspections(),
        listDepartmentPeerEngineers()
      ]);
      setAssignments(asgnItems);
      setInspections(reportItems);
      setPeerEngineers(peers);
    } catch (err) {
      setError(err?.message || 'Unable to load your inspections right now.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openAssignmentModal = useCallback(async (assignmentId, startInEdit = false) => {
    setSelectedAssignment({ assignment_id: assignmentId });
    setModalLoading(true);
    setModalBanner({ type: '', text: '' });
    setEditErrors({});
    setEditMode(startInEdit);
    try {
      const detail = await fetchEngineerAssignment(assignmentId);
      setSelectedAssignment(detail);
      setEditForm({
        roadId: detail.road_id || '',
        roadName: detail.road_name || '',
        location: detail.location || '',
        deadline: detail.deadline_input || '',
        assignedEngineerId: detail.assigned_engineer_id || ''
      });
    } catch (err) {
      setModalBanner({
        type: 'error',
        text: err?.message || 'Unable to load assignment details.'
      });
    } finally {
      setModalLoading(false);
    }
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const asgnId = (params.get('assignment') || '').trim();
    if (asgnId) {
      setActiveTab('ASSIGNMENTS');
      openAssignmentModal(asgnId, false);
    }
  }, [openAssignmentModal]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (activeTab && activeTab !== 'ASSIGNMENTS') {
      params.set('tab', activeTab);
    } else {
      params.delete('tab');
    }
    if (searchQuery.trim()) {
      params.set('q', searchQuery.trim());
    } else {
      params.delete('q');
    }
    const qs = params.toString();
    window.history.replaceState({}, '', qs ? `/engineer/inspections?${qs}` : '/engineer/inspections');
  }, [activeTab, searchQuery]);

  const openInspectionDetailPage = (inspectionId) => {
    const currentUrl = `${window.location.pathname}${window.location.search}`;
    saveInspectionReturnPath('engineer', currentUrl);
    navigate(`/engineer/inspections/${encodeURIComponent(inspectionId)}`);
  };

  const handleStartAssignment = async (item) => {
    if (!item?.assignment_id || startingId) return;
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

  const handleSaveAssignmentEdit = async (event) => {
    event.preventDefault();
    if (!selectedAssignment?.assignment_id || savingEdit) return;
    setSavingEdit(true);
    setEditErrors({});
    setModalBanner({ type: '', text: '' });
    try {
      const res = await updateEngineerAssignment(selectedAssignment.assignment_id, {
        road_id: editForm.roadId.trim(),
        road_name: editForm.roadName.trim(),
        location: editForm.location.trim(),
        deadline: editForm.deadline,
        assigned_engineer_id: editForm.assignedEngineerId
      });
      if (
        res.assignment &&
        res.assignment.assigned_engineer_id !== selectedAssignment.assigned_engineer_id
      ) {
        // Reassigned to another engineer in department; close modal and refresh list
        setSelectedAssignment(null);
        loadAll();
      } else {
        setSelectedAssignment(res.assignment);
        setEditMode(false);
        setModalBanner({ type: 'success', text: res.message || 'Assignment updated successfully.' });
        loadAll();
      }
    } catch (err) {
      const mapped = {};
      if (err?.fieldErrors) {
        if (err.fieldErrors.road_id) mapped.roadId = err.fieldErrors.road_id;
        if (err.fieldErrors.road_name) mapped.roadName = err.fieldErrors.road_name;
        if (err.fieldErrors.location) mapped.location = err.fieldErrors.location;
        if (err.fieldErrors.deadline) mapped.deadline = err.fieldErrors.deadline;
        if (err.fieldErrors.assigned_engineer_id) {
          mapped.assignedEngineerId = err.fieldErrors.assigned_engineer_id;
        }
      }
      setEditErrors(mapped);
      setModalBanner({
        type: 'error',
        text: err?.message || 'Unable to update assignment right now.'
      });
    } finally {
      setSavingEdit(false);
    }
  };

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredReports = inspections.filter((item) => {
    const matchesTab = activeTab === 'ALL' ? true : item.status === activeTab;
    if (!matchesTab) return false;
    if (!normalizedQuery) return true;
    return [item.inspection_id, item.road_id, item.road_name, item.road_location]
      .filter(Boolean)
      .some((val) => String(val).toLowerCase().includes(normalizedQuery));
  });
  const filteredAssignments = assignments.filter((asgn) => {
    if (!normalizedQuery) return true;
    return [asgn.assignment_id, asgn.road_id, asgn.road_name, asgn.location, asgn.completed_report_id]
      .filter(Boolean)
      .some((val) => String(val).toLowerCase().includes(normalizedQuery));
  });

  return (
    <EngineerPortalShell
      activeItemId="my-inspections"
      title="My Inspections"
      subtitle="Start assigned inspections, resume saved drafts, or review submitted field reports."
    >
      <div className="srams-insp-list-stack" data-testid="my-inspections-page">
        <section className="portal-card srams-insp-list-header">
          <div>
            <h2>My Inspections</h2>
            <p>
              View scheduled department assignments assigned to you or start an independent inspection anytime.
            </p>
          </div>
          <button
            type="button"
            className="srams-insp-btn-primary"
            onClick={() => navigate('/engineer/inspections/new')}
            data-testid="my-inspections-new-btn"
          >
            <AdminUiIcon name="plus" size={16} />
            <span>New Inspection</span>
          </button>
        </section>

        <div className="srams-insp-filter-bar">
          <div className="srams-insp-filter-row">
            {[
              { id: 'ASSIGNMENTS', label: `Assigned (${assignments.length})` },
              { id: 'ALL', label: `All Reports (${inspections.length})` },
              {
                id: 'DRAFT',
                label: `Drafts (${inspections.filter((i) => i.status === 'DRAFT').length})`
              },
              {
                id: 'SUBMITTED',
                label: `Submitted (${inspections.filter((i) => i.status === 'SUBMITTED').length})`
              }
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                className={`srams-insp-filter-pill ${activeTab === tab.id ? 'is-active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
                data-testid={`tab-${tab.id.toLowerCase()}`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <input
            type="search"
            className="srams-insp-search-input"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search Inspection ID, Road ID, or Location..."
            aria-label="Search inspections"
            data-testid="engineer-inspections-search"
          />
        </div>

        {loading ? (
          <div className="portal-card srams-insp-state-card">
            <p>Loading your inspection workspace...</p>
          </div>
        ) : error ? (
          <div className="portal-card srams-insp-state-card" role="alert">
            <p>{error}</p>
            <button type="button" className="srams-insp-btn-secondary" onClick={loadAll}>
              Retry
            </button>
          </div>
        ) : activeTab === 'ASSIGNMENTS' ? (
          filteredAssignments.length === 0 ? (
            <div className="portal-card srams-eng-empty-state" data-testid="my-assignments-empty">
              <div className="srams-eng-empty-icon" aria-hidden="true">
                <AdminUiIcon name="clipboard" size={24} />
              </div>
              <h3>No scheduled inspections assigned</h3>
              <p>
                {normalizedQuery
                  ? 'Try adjusting your search query.'
                  : 'Department inspections assigned to you by an administrator will appear here. You can still start an independent inspection anytime.'}
              </p>
            </div>
          ) : (
            <div className="srams-insp-cards-grid" data-testid="engineer-assignments-grid">
              {filteredAssignments.map((asgn) => {
                const isPending = asgn.status === 'Pending';
                const dlClass =
                  asgn.deadline_status === 'Missed'
                    ? 'is-missed'
                    : asgn.deadline_status === 'On Time'
                    ? 'is-ontime'
                    : 'is-upcoming';
                return (
                  <article
                    key={asgn.assignment_id}
                    className="portal-card srams-insp-item-card"
                    data-testid={`engineer-assignment-card-${asgn.assignment_id}`}
                  >
                    <div className="srams-insp-item-top">
                      <div>
                        <span className="srams-insp-item-id">{asgn.assignment_id}</span>
                        <h4>
                          <span className="srams-wiz-mono">{asgn.road_id}</span> &mdash; {asgn.road_name}
                        </h4>
                        <p>{asgn.location}</p>
                      </div>
                      <div className="srams-asgn-card-pills">
                        <span
                          className={`srams-asgn-status-pill ${
                            isPending ? 'is-pending' : 'is-completed'
                          }`}
                        >
                          {asgn.status}
                        </span>
                        <span className={`srams-asgn-deadline-pill ${dlClass}`}>
                          {asgn.deadline_status}
                        </span>
                      </div>
                    </div>

                    <div className="srams-insp-item-meta">
                      <span>Deadline: {asgn.deadline_display}</span>
                      {asgn.completed_report_id && (
                        <span>Report: {asgn.completed_report_id}</span>
                      )}
                    </div>

                    <div className="srams-insp-item-actions srams-asgn-row-actions">
                      <button
                        type="button"
                        className="srams-insp-btn-secondary"
                        onClick={() => openAssignmentModal(asgn.assignment_id, false)}
                        data-testid={`eng-view-asgn-${asgn.assignment_id}`}
                      >
                        {isPending ? 'Details / Edit' : 'Assignment Info'}
                      </button>
                      {!isPending && asgn.completed_report_id && (
                        <button
                          type="button"
                          className="srams-insp-btn-primary"
                          onClick={() => openInspectionDetailPage(asgn.completed_report_id)}
                          data-testid={`eng-detail-report-${asgn.completed_report_id}`}
                        >
                          Detail
                        </button>
                      )}
                      {isPending && (
                        <button
                          type="button"
                          className="srams-insp-btn-primary"
                          disabled={startingId === asgn.assignment_id}
                          onClick={() => handleStartAssignment(asgn)}
                          data-testid={`eng-start-asgn-${asgn.assignment_id}`}
                        >
                          {startingId === asgn.assignment_id
                            ? 'Starting...'
                            : asgn.active_draft_id
                            ? 'Resume Inspection'
                            : 'Start Inspection'}
                        </button>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )
        ) : filteredReports.length === 0 ? (
          <div className="portal-card srams-eng-empty-state" data-testid="my-inspections-empty">
            <div className="srams-eng-empty-icon" aria-hidden="true">
              <AdminUiIcon name="clipboard" size={24} />
            </div>
            <h3>No inspections found</h3>
            <p>
              {activeTab === 'ALL'
                ? 'Start a scheduled or independent road inspection to record observations and photographs.'
                : `You have no ${activeTab.toLowerCase()} inspection reports right now.`}
            </p>
          </div>
        ) : (
          <div className="srams-insp-cards-grid">
            {filteredReports.map((item) => {
              const priorityMeta = getPriorityMeta(item.recommended_priority);
              const isDraft = item.status === 'DRAFT';
              const targetUrl = item.assignment_id
                ? `/engineer/inspections/form?assignment=${encodeURIComponent(
                    item.assignment_id
                  )}&draft=${encodeURIComponent(item.inspection_id)}`
                : `/engineer/inspections/form?draft=${encodeURIComponent(item.inspection_id)}`;

              return (
                <article
                  key={item.inspection_id}
                  className="portal-card srams-insp-item-card"
                  data-testid={`inspection-row-${item.inspection_id}`}
                >
                  <div className="srams-insp-item-top">
                    <div>
                      <span className="srams-insp-item-id">
                        {item.inspection_id}
                        {item.assignment_id ? ` • Scheduled (${item.assignment_id})` : ''}
                      </span>
                      <h4>{item.road_id || 'Road ID not yet entered'}</h4>
                      <p>{item.road_location || 'Location pending'}</p>
                    </div>
                    <span
                      className={`srams-insp-status-pill ${
                        isDraft ? 'is-draft' : 'is-submitted'
                      }`}
                    >
                      {isDraft ? 'Draft' : 'Submitted'}
                    </span>
                  </div>

                  <div className="srams-insp-item-meta">
                    <span>
                      Date: {item.inspection_date} ({item.inspection_time})
                    </span>
                    <span>Photos: {item.photo_count}/5</span>
                    {priorityMeta && (
                      <span
                        className="srams-insp-priority-badge"
                        style={{
                          backgroundColor: priorityMeta.bg,
                          color: priorityMeta.fg
                        }}
                      >
                        {priorityMeta.title}
                      </span>
                    )}
                  </div>

                  <div className="srams-insp-item-actions">
                    <button
                      type="button"
                      className={isDraft ? 'srams-insp-btn-primary' : 'srams-insp-btn-secondary'}
                      onClick={() =>
                        isDraft ? navigate(targetUrl) : openInspectionDetailPage(item.inspection_id)
                      }
                      data-testid={`open-inspection-${item.inspection_id}`}
                    >
                      {isDraft ? 'Continue Draft' : 'Detail'}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>

      {/* Engineer Assignment Detail / Permitted Edit Modal */}
      {selectedAssignment && (
        <div
          className="srams-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="eng-asgn-modal-title"
          data-testid="engineer-assignment-modal"
        >
          <div className="srams-modal-panel srams-asgn-modal">
            <div className="srams-asgn-modal-head">
              <div>
                <span className="srams-insp-section-tag">
                  Assignment {selectedAssignment.assignment_id}
                </span>
                <h3 id="eng-asgn-modal-title">
                  {selectedAssignment.road_name || 'Assignment Details'}
                </h3>
              </div>
              <button
                type="button"
                className="srams-asgn-modal-close"
                aria-label="Close modal"
                onClick={() => setSelectedAssignment(null)}
              >
                <AdminUiIcon name="close" size={18} />
              </button>
            </div>

            {modalLoading ? (
              <p className="srams-asgn-modal-msg">Loading assignment details...</p>
            ) : (
              <div className="srams-asgn-modal-body">
                {modalBanner.text && (
                  <div
                    className={`form-alert ${
                      modalBanner.type === 'success' ? 'is-success' : 'is-error'
                    }`}
                  >
                    <span>{modalBanner.text}</span>
                  </div>
                )}

                <div className="srams-asgn-modal-badges">
                  <span
                    className={`srams-asgn-status-pill ${
                      selectedAssignment.status === 'Completed' ? 'is-completed' : 'is-pending'
                    }`}
                  >
                    {selectedAssignment.status}
                  </span>
                  <span
                    className={`srams-asgn-deadline-pill ${
                      selectedAssignment.deadline_status === 'Missed'
                        ? 'is-missed'
                        : selectedAssignment.deadline_status === 'On Time'
                        ? 'is-ontime'
                        : 'is-upcoming'
                    }`}
                  >
                    {selectedAssignment.deadline_status}
                  </span>

                  {selectedAssignment.status === 'Pending' && !editMode && (
                    <button
                      type="button"
                      className="btn btn-outline btn-sm ms-auto"
                      onClick={() => setEditMode(true)}
                      data-testid="eng-modal-edit-btn"
                    >
                      <AdminUiIcon name="edit" size={14} />
                      <span>Edit Assignment</span>
                    </button>
                  )}
                </div>

                {editMode && selectedAssignment.status === 'Pending' ? (
                  <form className="srams-asgn-edit-form" onSubmit={handleSaveAssignmentEdit}>
                    <div className="srams-asgn-form-grid">
                      <div className="form-field">
                        <label htmlFor="eng-edit-road-id">Road ID</label>
                        <input
                          id="eng-edit-road-id"
                          type="text"
                          value={editForm.roadId}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, roadId: e.target.value }))
                          }
                        />
                        {editErrors.roadId && (
                          <span className="field-error">{editErrors.roadId}</span>
                        )}
                      </div>

                      <div className="form-field">
                        <label htmlFor="eng-edit-road-name">Road Name</label>
                        <input
                          id="eng-edit-road-name"
                          type="text"
                          value={editForm.roadName}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, roadName: e.target.value }))
                          }
                        />
                        {editErrors.roadName && (
                          <span className="field-error">{editErrors.roadName}</span>
                        )}
                      </div>

                      <div className="form-field srams-asgn-span-2">
                        <label htmlFor="eng-edit-location">Location</label>
                        <input
                          id="eng-edit-location"
                          type="text"
                          value={editForm.location}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, location: e.target.value }))
                          }
                        />
                        {editErrors.location && (
                          <span className="field-error">{editErrors.location}</span>
                        )}
                      </div>

                      <div className="form-field">
                        <label htmlFor="eng-edit-deadline">Inspection Deadline</label>
                        <input
                          id="eng-edit-deadline"
                          type="datetime-local"
                          value={editForm.deadline}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, deadline: e.target.value }))
                          }
                        />
                        {editErrors.deadline && (
                          <span className="field-error">{editErrors.deadline}</span>
                        )}
                      </div>

                      <div className="form-field">
                        <label htmlFor="eng-edit-reassign">
                          Reassign Within Department
                        </label>
                        <select
                          id="eng-edit-reassign"
                          value={editForm.assignedEngineerId}
                          onChange={(e) =>
                            setEditForm((prev) => ({
                              ...prev,
                              assignedEngineerId: e.target.value
                            }))
                          }
                        >
                          {peerEngineers.map((p) => (
                            <option key={p.engineer_id} value={p.engineer_id}>
                              {p.full_name} ({p.engineer_id})
                            </option>
                          ))}
                        </select>
                        {editErrors.assignedEngineerId && (
                          <span className="field-error">{editErrors.assignedEngineerId}</span>
                        )}
                      </div>
                    </div>

                    <div className="srams-asgn-modal-actions">
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        onClick={() => setEditMode(false)}
                        disabled={savingEdit}
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        className="btn btn-teal btn-sm"
                        disabled={savingEdit}
                        data-testid="eng-save-assignment-btn"
                      >
                        {savingEdit ? 'Saving...' : 'Save Changes'}
                      </button>
                    </div>
                  </form>
                ) : (
                  <dl className="srams-asgn-detail-dl">
                    <div>
                      <dt>Road ID</dt>
                      <dd className="srams-wiz-mono">{selectedAssignment.road_id}</dd>
                    </div>
                    <div>
                      <dt>Location</dt>
                      <dd>{selectedAssignment.location}</dd>
                    </div>
                    <div>
                      <dt>Scheduled Inspection Deadline</dt>
                      <dd>{selectedAssignment.deadline_display}</dd>
                    </div>
                    {selectedAssignment.completed_report_id && (
                      <div>
                        <dt>Submitted Report</dt>
                        <dd className="srams-wiz-mono">
                          {selectedAssignment.completed_report_id}
                        </dd>
                      </div>
                    )}
                  </dl>
                )}

                {selectedAssignment.status === 'Pending' && !editMode && (
                  <div className="srams-asgn-modal-actions">
                    <button
                      type="button"
                      className="btn btn-teal"
                      onClick={() => {
                        const target = selectedAssignment;
                        setSelectedAssignment(null);
                        handleStartAssignment(target);
                      }}
                    >
                      {selectedAssignment.active_draft_id
                        ? 'Resume Inspection'
                        : 'Start Inspection'}
                    </button>
                  </div>
                )}

                {selectedAssignment.linked_report && (
                  <div className="srams-asgn-report-box">
                    <div className="srams-asgn-report-head">
                      <h4>
                        Submitted Report Summary ({selectedAssignment.linked_report.inspection_id})
                      </h4>
                      <button
                        type="button"
                        className="btn btn-teal btn-sm"
                        onClick={() => {
                          const repId = selectedAssignment.linked_report.inspection_id;
                          setSelectedAssignment(null);
                          openInspectionDetailPage(repId);
                        }}
                      >
                        Detail
                      </button>
                    </div>
                    <dl className="srams-asgn-detail-dl">
                      <div>
                        <dt>Damage Assessment</dt>
                        <dd>
                          {selectedAssignment.linked_report.is_damage_present
                            ? `Yes — ${selectedAssignment.linked_report.damage_types?.join(', ')} (${selectedAssignment.linked_report.damage_severity})`
                            : 'No damage reported'}
                        </dd>
                      </div>
                      <div>
                        <dt>Safety Condition</dt>
                        <dd>{selectedAssignment.linked_report.safety_condition}</dd>
                      </div>
                      <div>
                        <dt>Proposed Maintenance Action</dt>
                        <dd>{selectedAssignment.linked_report.proposed_maintenance_action}</dd>
                      </div>
                      <div>
                        <dt>Recommended Priority</dt>
                        <dd>{selectedAssignment.linked_report.recommended_priority}</dd>
                      </div>
                    </dl>
                  </div>
                )}

                <div className="srams-asgn-history-box">
                  <h4>Activity History</h4>
                  {selectedAssignment.activity_history?.length > 0 ? (
                    <ul className="srams-asgn-history-list">
                      {selectedAssignment.activity_history.map((act) => (
                        <li key={act.activity_id} className="srams-asgn-history-item">
                          <div className="srams-asgn-history-top">
                            <strong>{act.action_type.replace('_', ' ')}</strong>
                            <span>{act.timestamp}</span>
                          </div>
                          <p>{act.summary}</p>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="srams-asgn-subcell">No history available.</p>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </EngineerPortalShell>
  );
}

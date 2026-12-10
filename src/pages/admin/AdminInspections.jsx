import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';
import DashboardSidebar from '../../components/admin/dashboard/DashboardSidebar.jsx';
import DashboardHeader from '../../components/admin/dashboard/DashboardHeader.jsx';
import SearchableSelect from '../../components/admin/SearchableSelect.jsx';
import { AdminUiIcon } from '../../components/Icons.jsx';
import { fetchDepartmentEngineers } from '../../services/engineerService.js';
import {
  fetchAdminAssignment,
  listAdminAssignments,
  updateAdminAssignment
} from '../../services/assignmentService.js';
import { listAdminInspections } from '../../services/inspectionService.js';
import {
  PRIORITY_OPTIONS,
  getPriorityMeta
} from '../../components/engineer/inspections/inspectionOptions.js';
import { saveInspectionReturnPath } from '../../utils/inspectionNavigation.js';
import '../../styles/adminDashboard.css';

function StatusBadge({ status }) {
  const isCompleted = status === 'Completed';
  return (
    <span className={`srams-asgn-status-pill ${isCompleted ? 'is-completed' : 'is-pending'}`}>
      {status}
    </span>
  );
}

function DeadlineBadge({ status }) {
  const cls =
    status === 'On Time'
      ? 'is-ontime'
      : status === 'Missed'
      ? 'is-missed'
      : 'is-upcoming';
  return <span className={`srams-asgn-deadline-pill ${cls}`}>{status}</span>;
}

function readInitialAdminInspectionFilters() {
  const params = new URLSearchParams(window.location.search);
  const tab = params.get('tab') === 'reports' ? 'reports' : 'scheduled';
  const parsedPage = Number.parseInt(params.get('page') || '1', 10);
  const parsedReportPage = Number.parseInt(params.get('rPage') || '1', 10);
  return {
    tab,
    search: params.get('search') || '',
    engineer: params.get('engineer') || '',
    status: params.get('status') || '',
    deadline: params.get('deadline') || '',
    sort: params.get('sort') === 'desc' ? 'desc' : 'asc',
    page: Number.isFinite(parsedPage) && parsedPage > 0 ? parsedPage : 1,
    rSearch: params.get('rSearch') || '',
    rPriority: params.get('rPriority') || '',
    rType: params.get('rType') || '',
    rPage: Number.isFinite(parsedReportPage) && parsedReportPage > 0 ? parsedReportPage : 1
  };
}

const REPORTS_PAGE_SIZE = 15;

export default function AdminInspections() {
  const { user, logout } = useAuth();
  const { navigate } = useRouter();
  const initialFilters = useMemo(() => readInitialAdminInspectionFilters(), []);

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isSigningOut, setIsSigningOut] = useState(false);

  const [activeTab, setActiveTab] = useState(initialFilters.tab);

  // Engineers filter & edit modal dropdown data (from existing Engineer Management API)
  const [engineers, setEngineers] = useState([]);
  const [successBanner, setSuccessBanner] = useState('');

  // Scheduled assignments table & filter state
  const [assignments, setAssignments] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [page, setPage] = useState(initialFilters.page);
  const [totalPages, setTotalPages] = useState(1);
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState('');

  const [searchQuery, setSearchQuery] = useState(initialFilters.search);
  const [engineerFilter, setEngineerFilter] = useState(initialFilters.engineer);
  const [statusFilter, setStatusFilter] = useState(initialFilters.status);
  const [deadlineFilter, setDeadlineFilter] = useState(initialFilters.deadline);
  const [sortDir, setSortDir] = useState(initialFilters.sort);

  // Submitted inspection reports state (scheduled + independent)
  const [submittedReports, setSubmittedReports] = useState([]);
  const [loadingReports, setLoadingReports] = useState(true);
  const [reportsError, setReportsError] = useState('');
  const [reportSearch, setReportSearch] = useState(initialFilters.rSearch);
  const [reportPriority, setReportPriority] = useState(initialFilters.rPriority);
  const [reportType, setReportType] = useState(initialFilters.rType);
  const [reportPage, setReportPage] = useState(initialFilters.rPage);

  const didMountFiltersRef = useRef(false);
  const didMountReportFiltersRef = useRef(false);

  // Detail / Edit modal state
  const [selectedAssignment, setSelectedAssignment] = useState(null);
  const [modalLoading, setModalLoading] = useState(false);
  const [modalError, setModalError] = useState('');
  const [editMode, setEditMode] = useState(false);
  const [editForm, setEditForm] = useState({
    roadId: '',
    roadName: '',
    location: '',
    assignedEngineerId: '',
    deadline: '',
    correctionReason: ''
  });
  const [editErrors, setEditErrors] = useState({});
  const [savingEdit, setSavingEdit] = useState(false);
  const [editBanner, setEditBanner] = useState({ type: '', text: '' });

  const engineerOptions = useMemo(
    () =>
      engineers.map((eng) => ({
        code: eng.engineer_id,
        name: `${eng.full_name} (${eng.engineer_id})`
      })),
    [engineers]
  );

  const loadEngineers = useCallback(async () => {
    try {
      const list = await fetchDepartmentEngineers();
      setEngineers(list);
    } catch {
      setEngineers([]);
    }
  }, []);

  const loadAssignments = useCallback(
    async (targetPage = page) => {
      setLoadingList(true);
      setListError('');
      try {
        const res = await listAdminAssignments({
          search: searchQuery.trim(),
          status: statusFilter,
          deadlineStatus: deadlineFilter,
          engineerId: engineerFilter,
          sort: sortDir,
          page: targetPage,
          pageSize: 15
        });
        setAssignments(res.assignments || []);
        setTotalCount(res.total || 0);
        setPage(res.page || 1);
        setTotalPages(res.total_pages || 1);
      } catch (err) {
        setListError(err?.message || 'Unable to load scheduled inspections right now.');
      } finally {
        setLoadingList(false);
      }
    },
    [searchQuery, statusFilter, deadlineFilter, engineerFilter, sortDir, page]
  );

  const loadSubmittedReports = useCallback(async () => {
    setLoadingReports(true);
    setReportsError('');
    try {
      const items = await listAdminInspections();
      setSubmittedReports(items);
    } catch (err) {
      setReportsError(err?.message || 'Unable to load submitted inspection reports right now.');
    } finally {
      setLoadingReports(false);
    }
  }, []);

  useEffect(() => {
    if (user?.department_id) {
      loadEngineers();
      loadSubmittedReports();
    }
  }, [user?.department_id, loadEngineers, loadSubmittedReports]);

  useEffect(() => {
    if (!user?.department_id) return;
    if (!didMountFiltersRef.current) {
      didMountFiltersRef.current = true;
      loadAssignments(initialFilters.page);
      return;
    }
    loadAssignments(1);
  }, [user?.department_id, searchQuery, statusFilter, deadlineFilter, engineerFilter, sortDir]);

  useEffect(() => {
    if (!didMountReportFiltersRef.current) {
      didMountReportFiltersRef.current = true;
      return;
    }
    setReportPage(1);
  }, [reportSearch, reportPriority, reportType]);

  useEffect(() => {
    const params = new URLSearchParams();
    if (activeTab === 'reports') params.set('tab', 'reports');
    if (searchQuery.trim()) params.set('search', searchQuery.trim());
    if (engineerFilter) params.set('engineer', engineerFilter);
    if (statusFilter) params.set('status', statusFilter);
    if (deadlineFilter) params.set('deadline', deadlineFilter);
    if (sortDir !== 'asc') params.set('sort', sortDir);
    if (page > 1) params.set('page', String(page));
    if (reportSearch.trim()) params.set('rSearch', reportSearch.trim());
    if (reportPriority) params.set('rPriority', reportPriority);
    if (reportType) params.set('rType', reportType);
    if (reportPage > 1) params.set('rPage', String(reportPage));

    const qs = params.toString();
    window.history.replaceState(
      {},
      '',
      qs ? `/admin/inspections?${qs}` : '/admin/inspections'
    );
  }, [
    activeTab,
    searchQuery,
    engineerFilter,
    statusFilter,
    deadlineFilter,
    sortDir,
    page,
    reportSearch,
    reportPriority,
    reportType,
    reportPage
  ]);

  const filteredReports = useMemo(() => {
    const q = reportSearch.trim().toLowerCase();
    return submittedReports.filter((item) => {
      if (reportPriority && item.recommended_priority !== reportPriority) return false;
      if (reportType === 'scheduled' && !item.assignment_id) return false;
      if (reportType === 'independent' && item.assignment_id) return false;
      if (!q) return true;
      return [
        item.inspection_id,
        item.road_id,
        item.road_name,
        item.road_location,
        item.engineer_name,
        item.engineer_id
      ]
        .filter(Boolean)
        .some((val) => String(val).toLowerCase().includes(q));
    });
  }, [submittedReports, reportSearch, reportPriority, reportType]);

  const reportTotalPages = Math.max(1, Math.ceil(filteredReports.length / REPORTS_PAGE_SIZE));
  const safeReportPage = Math.min(reportPage, reportTotalPages);
  const pagedReports = useMemo(() => {
    const start = (safeReportPage - 1) * REPORTS_PAGE_SIZE;
    return filteredReports.slice(start, start + REPORTS_PAGE_SIZE);
  }, [filteredReports, safeReportPage]);

  const openInspectionDetailPage = useCallback(
    (inspectionId) => {
      const currentUrl = `${window.location.pathname}${window.location.search}`;
      saveInspectionReturnPath('admin', currentUrl);
      navigate(`/admin/inspections/${encodeURIComponent(inspectionId)}`);
    },
    [navigate]
  );

  const openAssignmentDetail = useCallback(async (assignmentId, startInEdit = false) => {
    setSelectedAssignment({ assignment_id: assignmentId });
    setModalLoading(true);
    setModalError('');
    setEditBanner({ type: '', text: '' });
    setEditErrors({});
    setEditMode(startInEdit);
    try {
      const detail = await fetchAdminAssignment(assignmentId);
      setSelectedAssignment(detail);
      setEditForm({
        roadId: detail.road_id || '',
        roadName: detail.road_name || '',
        location: detail.location || '',
        assignedEngineerId: detail.assigned_engineer_id || '',
        deadline: detail.deadline_input || '',
        correctionReason: ''
      });
    } catch (err) {
      setModalError(err?.message || 'Unable to load assignment details.');
    } finally {
      setModalLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!user?.department_id) return;
    const params = new URLSearchParams(window.location.search);
    const asgnId = (params.get('assignment') || '').trim();
    const scheduledId = (params.get('scheduled') || '').trim();
    const scheduledEngineer = (params.get('engineer') || '').trim();

    if (scheduledId) {
      setSuccessBanner(
        `Inspection ${scheduledId} scheduled successfully${
          scheduledEngineer ? ` for ${scheduledEngineer}` : ''
        }.`
      );
      window.history.replaceState({}, '', '/admin/inspections');
    }
    if (asgnId) {
      openAssignmentDetail(asgnId, false);
    }
  }, [user?.department_id, openAssignmentDetail]);

  if (!user) return null;

  const handleLogout = async () => {
    if (isSigningOut) return;
    setIsSigningOut(true);
    try {
      await logout();
      navigate('/admin/login', { replace: true });
    } finally {
      setIsSigningOut(false);
    }
  };

  const handleSaveAssignmentEdit = async (event) => {
    event.preventDefault();
    if (!selectedAssignment?.assignment_id || savingEdit) return;
    setSavingEdit(true);
    setEditErrors({});
    setEditBanner({ type: '', text: '' });

    const isCompleted = selectedAssignment.status === 'Completed';
    if (isCompleted && !editForm.correctionReason.trim()) {
      setEditErrors({ correctionReason: 'Please enter a reason for the administrative correction.' });
      setSavingEdit(false);
      return;
    }

    try {
      const payload = {
        road_id: editForm.roadId.trim(),
        road_name: editForm.roadName.trim(),
        location: editForm.location.trim(),
        deadline: editForm.deadline
      };
      if (!isCompleted) {
        payload.assigned_engineer_id = editForm.assignedEngineerId;
      } else {
        payload.correction_reason = editForm.correctionReason.trim();
      }
      const res = await updateAdminAssignment(selectedAssignment.assignment_id, payload);
      setSelectedAssignment(res.assignment);
      setEditMode(false);
      setEditBanner({ type: 'success', text: res.message || 'Assignment updated successfully.' });
      loadAssignments(page);
    } catch (err) {
      const mapped = {};
      if (err?.fieldErrors) {
        if (err.fieldErrors.road_id) mapped.roadId = err.fieldErrors.road_id;
        if (err.fieldErrors.road_name) mapped.roadName = err.fieldErrors.road_name;
        if (err.fieldErrors.location) mapped.location = err.fieldErrors.location;
        if (err.fieldErrors.assigned_engineer_id) {
          mapped.assignedEngineerId = err.fieldErrors.assigned_engineer_id;
        }
        if (err.fieldErrors.deadline) mapped.deadline = err.fieldErrors.deadline;
      }
      setEditErrors(mapped);
      setEditBanner({
        type: 'error',
        text: err?.message || 'Unable to update the assignment right now.'
      });
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <div className="srams-dashboard-shell" data-testid="admin-inspections-shell">
      <DashboardSidebar
        user={user}
        activeItemId="inspections"
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileSidebarOpen}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNavigateItem={(item) => item?.path && navigate(item.path)}
        onOpenProfile={() => navigate('/admin/portal')}
        onOpenAccountSettings={() => navigate('/admin/portal#portal-account-heading')}
      />

      <div className="srams-dashboard-main-column">
        <DashboardHeader
          title="Inspection Management"
          subtitle="Monitor scheduled road inspections, engineer assignments, and departmental completion."
          user={user}
          isSigningOut={isSigningOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onOpenProfile={() => navigate('/admin/portal')}
          onOpenAccountSettings={() => navigate('/admin/portal#portal-account-heading')}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content srams-asgn-workspace">
          {/* Page Toolbar */}
          <div className="srams-eng-toolbar srams-asgn-toolbar">
            <div className="srams-eng-toolbar-info">
              <span className="srams-eng-dept-tag">
                <AdminUiIcon name="department" size={15} />
                <span>{user.department_name}</span>
              </span>

              <div className="srams-insp-filter-row" role="tablist" aria-label="Inspection views">
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'scheduled'}
                  className={`srams-insp-filter-pill ${activeTab === 'scheduled' ? 'is-active' : ''}`}
                  onClick={() => setActiveTab('scheduled')}
                  data-testid="admin-tab-scheduled"
                >
                  Scheduled Assignments ({totalCount})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeTab === 'reports'}
                  className={`srams-insp-filter-pill ${activeTab === 'reports' ? 'is-active' : ''}`}
                  onClick={() => setActiveTab('reports')}
                  data-testid="admin-tab-reports"
                >
                  Submitted Reports ({submittedReports.length})
                </button>
              </div>
            </div>

            <div className="srams-eng-toolbar-actions">
              <button
                type="button"
                className="btn btn-teal srams-asgn-open-form-btn"
                onClick={() => navigate('/admin/inspections/new')}
                data-testid="open-schedule-inspection-btn"
              >
                <AdminUiIcon name="plus" size={16} />
                <span>Schedule Inspection</span>
              </button>
            </div>
          </div>

          {successBanner && (
            <div
              className="form-alert is-success"
              role="status"
              data-testid="schedule-inspection-banner"
            >
              <AdminUiIcon name="check" size={18} />
              <span>{successBanner}</span>
            </div>
          )}

          {/* Scheduled Inspections Table */}
          {activeTab === 'scheduled' ? (
          <section
            className="srams-workspace-card srams-asgn-card"
            aria-labelledby="scheduled-inspections-heading"
            data-testid="scheduled-inspections-section"
          >
            <div className="srams-workspace-header">
              <div>
                <h2 id="scheduled-inspections-heading" className="srams-workspace-title">
                  Scheduled Inspections ({totalCount})
                </h2>
                <p className="srams-asgn-card-sub">
                  Department assignment queue, deadline tracking, and completed inspection reports.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={() => loadAssignments(page)}
                disabled={loadingList}
                data-testid="refresh-assignments-btn"
              >
                Refresh
              </button>
            </div>

            {/* Filters Bar */}
            <div className="srams-asgn-filters-bar">
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search Road ID or Road Name..."
                aria-label="Search Road ID or Road Name"
                data-testid="filter-search-input"
              />

              <select
                value={engineerFilter}
                onChange={(e) => setEngineerFilter(e.target.value)}
                aria-label="Filter by Assigned Engineer"
                data-testid="filter-engineer-select"
              >
                <option value="">All Engineers</option>
                {engineers.map((eng) => (
                  <option key={eng.engineer_id} value={eng.engineer_id}>
                    {eng.full_name} ({eng.engineer_id})
                  </option>
                ))}
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter by Inspection Status"
                data-testid="filter-status-select"
              >
                <option value="">All Inspection Statuses</option>
                <option value="Pending">Pending</option>
                <option value="Completed">Completed</option>
              </select>

              <select
                value={deadlineFilter}
                onChange={(e) => setDeadlineFilter(e.target.value)}
                aria-label="Filter by Deadline Status"
                data-testid="filter-deadline-select"
              >
                <option value="">All Deadline Statuses</option>
                <option value="Upcoming">Upcoming</option>
                <option value="On Time">On Time</option>
                <option value="Missed">Missed</option>
              </select>

              <select
                value={sortDir}
                onChange={(e) => setSortDir(e.target.value)}
                aria-label="Sort by Deadline"
                data-testid="sort-deadline-select"
              >
                <option value="asc">Deadline: Earliest First</option>
                <option value="desc">Deadline: Latest First</option>
              </select>
            </div>

            {loadingList ? (
              <div className="srams-asgn-empty" data-testid="assignments-loading">
                <p>Loading scheduled inspections...</p>
              </div>
            ) : listError ? (
              <div className="form-alert is-error" role="alert">
                <AdminUiIcon name="alert" size={18} />
                <span>{listError}</span>
              </div>
            ) : assignments.length === 0 ? (
              <div className="srams-asgn-empty" data-testid="assignments-empty">
                <div className="srams-map-empty-icon" aria-hidden="true">
                  <AdminUiIcon name="clipboard" size={24} />
                </div>
                <h3>No scheduled inspections found</h3>
                <p>
                  {searchQuery || statusFilter || deadlineFilter || engineerFilter
                    ? 'Try adjusting your search or filter criteria.'
                    : 'Schedule an inspection to assign a Civil Engineer and set a deadline.'}
                </p>
                {!searchQuery && !statusFilter && !deadlineFilter && !engineerFilter && (
                  <button
                    type="button"
                    className="btn btn-teal btn-sm"
                    onClick={() => navigate('/admin/inspections/new')}
                    data-testid="empty-schedule-inspection-btn"
                  >
                    <AdminUiIcon name="plus" size={15} />
                    <span>Schedule Inspection</span>
                  </button>
                )}
              </div>
            ) : (
              <>
                <div className="table-responsive">
                  <table className="srams-eng-table srams-asgn-table" data-testid="scheduled-inspections-table">
                    <thead>
                      <tr>
                        <th scope="col">Road ID</th>
                        <th scope="col">Road Name</th>
                        <th scope="col">Assigned Engineer</th>
                        <th scope="col">Deadline</th>
                        <th scope="col">Inspection Status</th>
                        <th scope="col">Deadline Status</th>
                        <th scope="col">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {assignments.map((item) => (
                        <tr
                          key={item.assignment_id}
                          data-testid={`assignment-row-${item.assignment_id}`}
                        >
                          <td>
                            <strong className="srams-wiz-mono">{item.road_id}</strong>
                            <div className="srams-asgn-subcell">{item.assignment_id}</div>
                          </td>
                          <td>
                            <strong>{item.road_name}</strong>
                            <div className="srams-asgn-subcell">{item.location}</div>
                          </td>
                          <td>
                            <strong>{item.assigned_engineer_name}</strong>
                            <div className="srams-asgn-subcell srams-wiz-mono">
                              {item.assigned_engineer_id}
                            </div>
                          </td>
                          <td className="srams-eng-nowrap">{item.deadline_display}</td>
                          <td>
                            <StatusBadge status={item.status} />
                          </td>
                          <td>
                            <DeadlineBadge status={item.deadline_status} />
                          </td>
                          <td className="srams-eng-nowrap">
                            <div className="srams-asgn-row-actions">
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={() =>
                                  item.status === 'Completed' && item.completed_report_id
                                    ? openInspectionDetailPage(item.completed_report_id)
                                    : openAssignmentDetail(item.assignment_id, false)
                                }
                                data-testid={`view-assignment-${item.assignment_id}`}
                              >
                                View
                              </button>
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={() => openAssignmentDetail(item.assignment_id, true)}
                                data-testid={`edit-assignment-${item.assignment_id}`}
                              >
                                Edit
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {totalPages > 1 && (
                  <div className="srams-asgn-pagination">
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={page <= 1}
                      onClick={() => loadAssignments(page - 1)}
                    >
                      Previous
                    </button>
                    <span>
                      Page {page} of {totalPages}
                    </span>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={page >= totalPages}
                      onClick={() => loadAssignments(page + 1)}
                    >
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </section>
          ) : (
          <section
            className="srams-workspace-card srams-asgn-card"
            aria-labelledby="submitted-reports-heading"
            data-testid="submitted-reports-section"
          >
            <div className="srams-workspace-header">
              <div>
                <h2 id="submitted-reports-heading" className="srams-workspace-title">
                  Submitted Inspection Reports ({filteredReports.length})
                </h2>
                <p className="srams-asgn-card-sub">
                  All completed scheduled and independent field inspection reports submitted in your department.
                </p>
              </div>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                onClick={loadSubmittedReports}
                disabled={loadingReports}
                data-testid="refresh-reports-btn"
              >
                Refresh
              </button>
            </div>

            <div className="srams-asgn-filters-bar srams-reports-filters-bar">
              <input
                type="search"
                value={reportSearch}
                onChange={(e) => setReportSearch(e.target.value)}
                placeholder="Search Inspection ID, Road ID, Road Name, or Engineer..."
                aria-label="Search submitted inspection reports"
                data-testid="reports-search-input"
              />

              <select
                value={reportType}
                onChange={(e) => setReportType(e.target.value)}
                aria-label="Filter by Inspection Type"
                data-testid="reports-type-select"
              >
                <option value="">All Inspection Types</option>
                <option value="scheduled">Scheduled Inspections</option>
                <option value="independent">Independent Inspections</option>
              </select>

              <select
                value={reportPriority}
                onChange={(e) => setReportPriority(e.target.value)}
                aria-label="Filter by Recommended Priority"
                data-testid="reports-priority-select"
              >
                <option value="">All Priorities</option>
                {PRIORITY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.title}
                  </option>
                ))}
              </select>
            </div>

            {loadingReports ? (
              <div className="srams-asgn-empty" data-testid="reports-loading">
                <p>Loading submitted inspection reports...</p>
              </div>
            ) : reportsError ? (
              <div className="form-alert is-error" role="alert">
                <AdminUiIcon name="alert" size={18} />
                <span>{reportsError}</span>
              </div>
            ) : pagedReports.length === 0 ? (
              <div className="srams-asgn-empty" data-testid="reports-empty">
                <div className="srams-map-empty-icon" aria-hidden="true">
                  <AdminUiIcon name="clipboard" size={24} />
                </div>
                <h3>No submitted inspection reports found</h3>
                <p>
                  {reportSearch || reportPriority || reportType
                    ? 'Try adjusting your search or filter criteria.'
                    : 'Submitted inspection reports from department engineers will appear here.'}
                </p>
              </div>
            ) : (
              <>
                <div className="table-responsive">
                  <table
                    className="srams-eng-table srams-asgn-table"
                    data-testid="submitted-reports-table"
                  >
                    <thead>
                      <tr>
                        <th scope="col">Inspection ID</th>
                        <th scope="col">Road</th>
                        <th scope="col">Engineer</th>
                        <th scope="col">Type</th>
                        <th scope="col">Recommended Priority</th>
                        <th scope="col">Date</th>
                        <th scope="col">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pagedReports.map((rep) => {
                        const priorityMeta = getPriorityMeta(rep.recommended_priority);
                        return (
                          <tr
                            key={rep.inspection_id}
                            data-testid={`submitted-report-row-${rep.inspection_id}`}
                          >
                            <td>
                              <strong className="srams-wiz-mono">{rep.inspection_id}</strong>
                              <div className="srams-asgn-subcell">
                                {rep.photo_count || 0} photos
                              </div>
                            </td>
                            <td>
                              <strong>
                                <span className="srams-wiz-mono">{rep.road_id}</span>
                                {rep.road_name ? ` — ${rep.road_name}` : ''}
                              </strong>
                              <div className="srams-asgn-subcell">{rep.road_location}</div>
                            </td>
                            <td>
                              <strong>{rep.engineer_name}</strong>
                              <div className="srams-asgn-subcell srams-wiz-mono">
                                {rep.engineer_id}
                              </div>
                            </td>
                            <td>
                              <span
                                className={`srams-asgn-status-pill ${
                                  rep.assignment_id ? 'is-completed' : 'is-pending'
                                }`}
                              >
                                {rep.assignment_id ? 'Scheduled' : 'Independent'}
                              </span>
                            </td>
                            <td>
                              {priorityMeta ? (
                                <span
                                  className="srams-insp-priority-badge"
                                  style={{
                                    backgroundColor: priorityMeta.bg,
                                    color: priorityMeta.fg,
                                    borderColor: priorityMeta.fg
                                  }}
                                >
                                  {priorityMeta.title}
                                </span>
                              ) : (
                                rep.recommended_priority || '—'
                              )}
                            </td>
                            <td className="srams-eng-nowrap">
                              {rep.inspection_date} ({rep.inspection_time})
                            </td>
                            <td className="srams-eng-nowrap">
                              <button
                                type="button"
                                className="btn btn-outline btn-sm"
                                onClick={() => openInspectionDetailPage(rep.inspection_id)}
                                data-testid={`view-inspection-${rep.inspection_id}`}
                              >
                                View
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {reportTotalPages > 1 && (
                  <div className="srams-asgn-pagination">
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={safeReportPage <= 1}
                      onClick={() => setReportPage(safeReportPage - 1)}
                    >
                      Previous
                    </button>
                    <span>
                      Page {safeReportPage} of {reportTotalPages}
                    </span>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={safeReportPage >= reportTotalPages}
                      onClick={() => setReportPage(safeReportPage + 1)}
                    >
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </section>
          )}
        </main>
      </div>

      {/* View / Edit / History Modal */}
      {selectedAssignment && (
        <div
          className="srams-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="asgn-modal-title"
          data-testid="assignment-detail-modal"
        >
          <div className="srams-modal-panel srams-asgn-modal">
            <div className="srams-asgn-modal-head">
              <div>
                <span className="srams-insp-section-tag">
                  Assignment {selectedAssignment.assignment_id}
                </span>
                <h3 id="asgn-modal-title">
                  {selectedAssignment.road_name || 'Inspection Assignment Details'}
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
            ) : modalError ? (
              <div className="form-alert is-error">{modalError}</div>
            ) : (
              <div className="srams-asgn-modal-body">
                {editBanner.text && (
                  <div
                    className={`form-alert ${
                      editBanner.type === 'success' ? 'is-success' : 'is-error'
                    }`}
                  >
                    <span>{editBanner.text}</span>
                  </div>
                )}

                <div className="srams-asgn-modal-badges">
                  <StatusBadge status={selectedAssignment.status} />
                  <DeadlineBadge status={selectedAssignment.deadline_status} />
                  {!editMode && (
                    <button
                      type="button"
                      className="btn btn-outline btn-sm ms-auto"
                      onClick={() => setEditMode(true)}
                      data-testid="modal-enable-edit-btn"
                    >
                      <AdminUiIcon name="edit" size={14} />
                      <span>
                        {selectedAssignment.status === 'Completed'
                          ? 'Record Correction'
                          : 'Edit Assignment'}
                      </span>
                    </button>
                  )}
                </div>

                {editMode ? (
                  <form className="srams-asgn-edit-form" onSubmit={handleSaveAssignmentEdit}>
                    <div className="srams-asgn-form-grid">
                      <div className="form-field">
                        <label htmlFor="edit-road-id">Road ID</label>
                        <input
                          id="edit-road-id"
                          type="text"
                          value={editForm.roadId}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, roadId: e.target.value }))
                          }
                          data-testid="edit-road-id-input"
                        />
                        {editErrors.roadId && (
                          <span className="field-error">{editErrors.roadId}</span>
                        )}
                      </div>

                      <div className="form-field">
                        <label htmlFor="edit-road-name">Road Name</label>
                        <input
                          id="edit-road-name"
                          type="text"
                          value={editForm.roadName}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, roadName: e.target.value }))
                          }
                          data-testid="edit-road-name-input"
                        />
                        {editErrors.roadName && (
                          <span className="field-error">{editErrors.roadName}</span>
                        )}
                      </div>

                      <div className="form-field srams-asgn-span-2">
                        <label htmlFor="edit-location">Location</label>
                        <input
                          id="edit-location"
                          type="text"
                          value={editForm.location}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, location: e.target.value }))
                          }
                          data-testid="edit-location-input"
                        />
                        {editErrors.location && (
                          <span className="field-error">{editErrors.location}</span>
                        )}
                      </div>

                      {selectedAssignment.status !== 'Completed' && (
                        <div className="form-field">
                          <label htmlFor="edit-engineer-select">Assigned Engineer</label>
                          <SearchableSelect
                            id="edit-engineer-select"
                            value={editForm.assignedEngineerId}
                            options={engineerOptions}
                            placeholder="Select engineer"
                            enableSearchThreshold={1}
                            searchPlaceholder="Search engineer..."
                            onSelect={(opt) =>
                              setEditForm((prev) => ({ ...prev, assignedEngineerId: opt.code }))
                            }
                          />
                          {editErrors.assignedEngineerId && (
                            <span className="field-error">{editErrors.assignedEngineerId}</span>
                          )}
                        </div>
                      )}

                      <div className="form-field">
                        <label htmlFor="edit-deadline">Inspection Deadline</label>
                        <input
                          id="edit-deadline"
                          type="datetime-local"
                          value={editForm.deadline}
                          onChange={(e) =>
                            setEditForm((prev) => ({ ...prev, deadline: e.target.value }))
                          }
                          data-testid="edit-deadline-input"
                        />
                        {editErrors.deadline && (
                          <span className="field-error">{editErrors.deadline}</span>
                        )}
                      </div>

                      {selectedAssignment.status === 'Completed' && (
                        <div className="form-field srams-asgn-span-2">
                          <label htmlFor="edit-correction-reason">
                            Administrative Correction Reason <span className="req-star">*</span>
                          </label>
                          <input
                            id="edit-correction-reason"
                            type="text"
                            value={editForm.correctionReason}
                            onChange={(e) =>
                              setEditForm((prev) => ({
                                ...prev,
                                correctionReason: e.target.value
                              }))
                            }
                            placeholder="State why an explicit post-completion correction is required"
                            data-testid="edit-correction-reason-input"
                          />
                          {editErrors.correctionReason && (
                            <span className="field-error">{editErrors.correctionReason}</span>
                          )}
                        </div>
                      )}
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
                        data-testid="save-assignment-edit-btn"
                      >
                        {savingEdit ? 'Saving...' : 'Save Changes'}
                      </button>
                    </div>
                  </form>
                ) : (
                  <dl className="srams-asgn-detail-dl">
                    <div>
                      <dt>Road ID</dt>
                      <dd>{selectedAssignment.road_id}</dd>
                    </div>
                    <div>
                      <dt>Location</dt>
                      <dd>{selectedAssignment.location}</dd>
                    </div>
                    <div>
                      <dt>Assigned Engineer</dt>
                      <dd>
                        {selectedAssignment.assigned_engineer_name} (
                        {selectedAssignment.assigned_engineer_id})
                      </dd>
                    </div>
                    <div>
                      <dt>Scheduled Deadline</dt>
                      <dd>{selectedAssignment.deadline_display}</dd>
                    </div>
                    {selectedAssignment.completed_report_id && (
                      <div>
                        <dt>Linked Report ID</dt>
                        <dd className="srams-wiz-mono">
                          {selectedAssignment.completed_report_id}
                        </dd>
                      </div>
                    )}
                  </dl>
                )}

                {/* Linked Inspection Report */}
                {selectedAssignment.linked_report && (
                  <div className="srams-asgn-report-box" data-testid="linked-inspection-report">
                    <div className="srams-asgn-report-head">
                      <h4>
                        Submitted Inspection Report ({selectedAssignment.linked_report.inspection_id})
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
                        View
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
                        <dt>Recommended Maintenance</dt>
                        <dd>
                          {selectedAssignment.linked_report.proposed_maintenance_action}
                          {selectedAssignment.linked_report.proposed_maintenance_deadline
                            ? ` (Target: ${selectedAssignment.linked_report.proposed_maintenance_deadline})`
                            : ''}
                        </dd>
                      </div>
                      <div>
                        <dt>Engineer Recommended Priority</dt>
                        <dd>
                          {(() => {
                            const meta = getPriorityMeta(
                              selectedAssignment.linked_report.recommended_priority
                            );
                            return meta ? (
                              <span
                                className="srams-insp-priority-badge"
                                style={{ backgroundColor: meta.bg, color: meta.fg }}
                              >
                                {meta.title}
                              </span>
                            ) : (
                              selectedAssignment.linked_report.recommended_priority
                            );
                          })()}
                        </dd>
                      </div>
                    </dl>
                    {selectedAssignment.linked_report.photographs?.length > 0 && (
                      <div className="srams-insp-review-photo-strip mt-2">
                        {selectedAssignment.linked_report.photographs.map((ph, idx) => (
                          <div key={ph.photo_id} className="srams-insp-review-thumb">
                            <img src={ph.url} alt={`Report evidence ${idx + 1}`} />
                            <span>#{idx + 1}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Activity History */}
                <div className="srams-asgn-history-box" data-testid="assignment-history-list">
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
                          <small>
                            By {act.actor_name} ({act.actor_id})
                          </small>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="srams-asgn-subcell">No activity recorded yet.</p>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

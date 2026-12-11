/**
 * Framework-agnostic SRAMS GIS HTTP & MVT URL Client (`/api/v1/*`).
 *
 * Strictly uses viewport / region / paginated queries and MVT vector tile URL templates.
 * Never loads the full national road network into browser memory.
 */

import {
  validateCitizenReportSubmit,
  validateGisCoverage,
  validateGisSummary,
  validateNationalOverview,
  validateRoadSearchResponse,
} from '../contracts/index.ts';
import type {
  AdminRegionSummary,
  BoundingBoxTuple,
  CitizenIssueType,
  CitizenReportSubmitResponse,
  GisCoverageResponse,
  GisSummaryResponse,
  MaintenanceActionItem,
  MaintenancePriority,
  MaintenanceQueueResponse,
  NationalOverviewResponse,
  RegionChildrenResponse,
  RegionListResponse,
  RoadCondition,
  RoadSearchResponse,
  RoadSegmentDetailResponse,
  RoadSegmentFeatureCollection,
  SegmentReportsResponse,
  WorkStatus,
} from '../contracts/index.ts';
import { MAX_IMAGE_UPLOAD_BYTES } from './constants.ts';

export class GisApiError extends Error {
  public readonly status: number;
  public readonly code: string;

  constructor(message: string, status = 0, code = 'GIS_ERROR') {
    super(message);
    this.name = 'GisApiError';
    this.status = status;
    this.code = code;
  }
}

export interface GisRequestOptions {
  signal?: AbortSignal;
  authToken?: string;
}

export interface GisClientConfig {
  baseUrl?: string;
  getAuthToken?: () => string;
  getCsrfToken?: () => string;
  credentials?: RequestCredentials;
  onUnauthorized?: (err: GisApiError) => void;
  fetchFn?: typeof fetch;
  validateContracts?: boolean;
}

export function createGisClient({
  baseUrl = '/api/v1',
  getAuthToken = () => '',
  getCsrfToken = undefined,
  credentials = undefined,
  onUnauthorized = undefined,
  fetchFn = undefined,
  validateContracts = false,
}: GisClientConfig = {}) {
  const apiBase = baseUrl.replace(/\/+$/, '');
  const resolveFetch = () => fetchFn || globalThis.fetch;

  async function requestJson<T>(
    pathWithQuery: string,
    {
      method = 'GET',
      body = undefined,
      signal,
      authToken = '',
    }: GisRequestOptions & { method?: string; body?: unknown } = {}
  ): Promise<T> {
    const headers: Record<string, string> = { Accept: 'application/json' };
    const token = authToken || (typeof getAuthToken === 'function' ? getAuthToken() : '');
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    } else if (
      typeof getCsrfToken === 'function' &&
      ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method.toUpperCase())
    ) {
      const csrfToken = getCsrfToken();
      if (csrfToken) {
        headers['X-CSRF-Token'] = csrfToken;
      }
    }

    const init: RequestInit = { method, headers, signal };
    if (credentials) {
      init.credentials = credentials;
    }
    if (body !== undefined) {
      if (typeof FormData !== 'undefined' && body instanceof FormData) {
        init.body = body;
      } else {
        headers['Content-Type'] = 'application/json';
        init.body = JSON.stringify(body);
      }
    }

    const fetcher = resolveFetch();
    const response = await fetcher(`${apiBase}${pathWithQuery}`, init);

    let parsed: { success?: boolean; data?: T; error?: { message?: string; code?: string } } | null = null;
    try {
      parsed = await response.json();
    } catch {
      parsed = null;
    }

    if (!response.ok || !parsed?.success) {
      const msg =
        parsed?.error?.message || `GIS service request failed (HTTP ${response.status || 'network'}).`;
      const err = new GisApiError(msg, response.status, parsed?.error?.code || 'GIS_ERROR');
      if (response.status === 401 && typeof onUnauthorized === 'function') {
        try {
          onUnauthorized(err);
        } catch {
          // Do not mask original 401 GisApiError
        }
      }
      throw err;
    }
    return parsed.data as T;
  }

  async function fetchParentRoads(
    {
      q = '',
      roadType = '',
      bbox = null,
      includeGeometry = false,
      limit = 25,
      offset = 0,
    }: {
      q?: string;
      roadType?: string;
      bbox?: string | number[] | null;
      includeGeometry?: boolean;
      limit?: number;
      offset?: number;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<Record<string, unknown>> {
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (roadType) params.set('road_type', roadType);
    if (bbox) params.set('bbox', Array.isArray(bbox) ? bbox.join(',') : bbox);
    if (includeGeometry) params.set('include_geometry', '1');
    if (limit) params.set('limit', String(limit));
    if (offset) params.set('offset', String(offset));
    const qs = params.toString();
    return requestJson<Record<string, unknown>>(`/roads${qs ? `?${qs}` : ''}`, options);
  }

  async function fetchParentRoadDetail(
    roadId: string,
    options: GisRequestOptions = {}
  ): Promise<Record<string, unknown>> {
    return requestJson<Record<string, unknown>>(`/roads/${encodeURIComponent(roadId)}`, options);
  }

  async function fetchParentRoadSegments(
    roadId: string,
    { limit = 250, offset = 0 }: { limit?: number; offset?: number } = {},
    options: GisRequestOptions = {}
  ): Promise<Record<string, unknown>> {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return requestJson<Record<string, unknown>>(
      `/roads/${encodeURIComponent(roadId)}/segments?${params.toString()}`,
      options
    );
  }

  async function fetchRegions(
    {
      regionType = '',
      parentId = '',
      q = '',
      includeGeometry = false,
      limit = 200,
    }: {
      regionType?: string;
      parentId?: string;
      q?: string;
      includeGeometry?: boolean;
      limit?: number;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<RegionListResponse> {
    const params = new URLSearchParams();
    if (regionType) params.set('region_type', regionType);
    if (parentId) params.set('parent_id', parentId);
    if (q) params.set('q', q);
    if (includeGeometry) params.set('include_geometry', '1');
    if (limit) params.set('limit', String(limit));
    return requestJson<RegionListResponse>(`/regions?${params.toString()}`, options);
  }

  async function fetchRegionDetail(
    regionId: string,
    { includeGeometry = true }: { includeGeometry?: boolean } = {},
    options: GisRequestOptions = {}
  ): Promise<AdminRegionSummary> {
    const params = new URLSearchParams({ include_geometry: includeGeometry ? '1' : '0' });
    return requestJson<AdminRegionSummary>(
      `/regions/${encodeURIComponent(regionId)}?${params.toString()}`,
      options
    );
  }

  async function fetchRegionChildren(
    regionId: string,
    { includeGeometry = false }: { includeGeometry?: boolean } = {},
    options: GisRequestOptions = {}
  ): Promise<RegionChildrenResponse> {
    const params = new URLSearchParams({ include_geometry: includeGeometry ? '1' : '0' });
    return requestJson<RegionChildrenResponse>(
      `/regions/${encodeURIComponent(regionId)}/children?${params.toString()}`,
      options
    );
  }

  async function fetchRoadSegmentsBbox(
    bbox: BoundingBoxTuple | string,
    {
      condition = '',
      highway = '',
      priority = '',
      regionId = '',
      limit = 500,
    }: {
      condition?: string;
      highway?: string;
      priority?: string;
      regionId?: string;
      limit?: number;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<RoadSegmentFeatureCollection> {
    const params = new URLSearchParams({
      bbox: Array.isArray(bbox) ? bbox.join(',') : String(bbox),
      limit: String(limit),
    });
    if (condition) params.set('condition', condition);
    if (highway) params.set('highway', highway);
    if (priority) params.set('priority', priority);
    if (regionId) params.set('region_id', regionId);
    return requestJson<RoadSegmentFeatureCollection>(`/road-segments?${params.toString()}`, options);
  }

  async function searchRoadSegments(
    {
      q = '',
      stateId = '',
      districtId = '',
      regionId = '',
      condition = '',
      highway = '',
      priority = '',
      lat = null,
      lon = null,
      groupBy = 'corridor',
      limit = 25,
    }: {
      q?: string;
      stateId?: string;
      districtId?: string;
      regionId?: string;
      condition?: string;
      highway?: string;
      priority?: string;
      lat?: number | null;
      lon?: number | null;
      groupBy?: 'corridor' | 'segment';
      limit?: number;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<RoadSearchResponse> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (q) params.set('q', q);
    if (stateId) params.set('state_id', stateId);
    if (districtId) params.set('district_id', districtId);
    if (regionId) params.set('region_id', regionId);
    if (condition) params.set('condition', condition);
    if (highway) params.set('highway', highway);
    if (priority) params.set('priority', priority);
    if (groupBy) params.set('group_by', groupBy);
    if (lat !== null && lon !== null && Number.isFinite(lat) && Number.isFinite(lon)) {
      params.set('lat', String(lat));
      params.set('lon', String(lon));
    }
    const data = await requestJson<RoadSearchResponse>(`/road-segments/search?${params.toString()}`, options);
    return validateContracts ? validateRoadSearchResponse(data) : data;
  }

  async function fetchRoadSegmentsByIds(
    segmentIds: ReadonlyArray<string> = [],
    { limit = 500 }: { limit?: number } = {},
    options: GisRequestOptions = {}
  ): Promise<RoadSegmentFeatureCollection> {
    const cleanIds = (segmentIds || [])
      .map((id) => String(id).trim())
      .filter(Boolean)
      .slice(0, limit);
    if (cleanIds.length === 0) {
      return { type: 'FeatureCollection', features: [], meta: { count: 0, limit } };
    }
    if (cleanIds.length > 40) {
      return requestJson<RoadSegmentFeatureCollection>('/road-segments/batch', {
        ...options,
        method: 'POST',
        body: { segment_ids: cleanIds, limit },
      });
    }
    const params = new URLSearchParams({
      segment_ids: cleanIds.join(','),
      limit: String(limit),
    });
    return requestJson<RoadSegmentFeatureCollection>(`/road-segments?${params.toString()}`, options);
  }

  async function fetchGisCoverage(
    {
      bbox = '',
      includeGeometry = false,
    }: {
      bbox?: BoundingBoxTuple | string;
      includeGeometry?: boolean;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<GisCoverageResponse> {
    const params = new URLSearchParams();
    if (bbox) params.set('bbox', Array.isArray(bbox) ? bbox.join(',') : String(bbox));
    if (includeGeometry) params.set('include_geometry', '1');
    const qs = params.toString();
    const data = await requestJson<GisCoverageResponse>(`/gis/coverage${qs ? `?${qs}` : ''}`, options);
    return validateContracts ? validateGisCoverage(data) : data;
  }

  async function fetchRoadSegmentDetail(
    segmentId: string,
    options: GisRequestOptions = {}
  ): Promise<RoadSegmentDetailResponse> {
    return requestJson<RoadSegmentDetailResponse>(
      `/road-segments/${encodeURIComponent(segmentId)}`,
      options
    );
  }

  async function fetchSegmentReports(
    segmentId: string,
    { limit = 25, offset = 0 }: { limit?: number; offset?: number } = {},
    options: GisRequestOptions = {}
  ): Promise<SegmentReportsResponse> {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return requestJson<SegmentReportsResponse>(
      `/road-segments/${encodeURIComponent(segmentId)}/reports?${params.toString()}`,
      options
    );
  }

  function validateImageUpload(imageFile: File | Blob | null | undefined) {
    if (imageFile && typeof imageFile.size === 'number' && imageFile.size > MAX_IMAGE_UPLOAD_BYTES) {
      throw new GisApiError(
        `Uploaded image exceeds the ${Math.round(MAX_IMAGE_UPLOAD_BYTES / (1024 * 1024))} MB upload limit.`,
        413,
        'IMAGE_TOO_LARGE'
      );
    }
  }

  async function submitCitizenReport(
    {
      latitude,
      longitude,
      locationAccuracyM = null,
      cameraBearingDeg = null,
      capturedAt = '',
      issueType = 'pothole',
      description = '',
      imageFile = null,
      imageFiles = [],
    }: {
      latitude: number;
      longitude: number;
      locationAccuracyM?: number | null;
      cameraBearingDeg?: number | null;
      capturedAt?: string;
      issueType?: CitizenIssueType | '';
      description?: string;
      imageFile?: File | Blob | null;
      imageFiles?: Array<File | Blob>;
    },
    options: GisRequestOptions = {}
  ): Promise<CitizenReportSubmitResponse> {
    const filesToUpload: Array<File | Blob> = [];
    if (Array.isArray(imageFiles) && imageFiles.length > 0) {
      for (const f of imageFiles) {
        if (f) {
          validateImageUpload(f);
          filesToUpload.push(f);
        }
      }
    } else if (imageFile) {
      validateImageUpload(imageFile);
      filesToUpload.push(imageFile);
    }

    const effectiveCapturedAt = capturedAt || new Date().toISOString();
    let payload: FormData | Record<string, unknown>;
    if (filesToUpload.length > 0 && typeof FormData !== 'undefined') {
      const form = new FormData();
      form.set('latitude', String(latitude));
      form.set('longitude', String(longitude));
      if (locationAccuracyM !== null && Number.isFinite(locationAccuracyM)) {
        form.set('location_accuracy_m', String(locationAccuracyM));
      }
      if (cameraBearingDeg !== null && Number.isFinite(cameraBearingDeg)) {
        form.set('camera_bearing_deg', String(cameraBearingDeg));
      }
      if (effectiveCapturedAt) form.set('captured_at', effectiveCapturedAt);
      if (issueType) form.set('issue_type', issueType);
      if (description) form.set('description', description);
      if (filesToUpload.length === 1) {
        form.set('image', filesToUpload[0]);
      } else {
        for (const f of filesToUpload) {
          form.append('images', f);
        }
      }
      payload = form;
    } else {
      payload = {
        latitude,
        longitude,
        ...(locationAccuracyM !== null && Number.isFinite(locationAccuracyM)
          ? { location_accuracy_m: locationAccuracyM }
          : {}),
        ...(cameraBearingDeg !== null && Number.isFinite(cameraBearingDeg)
          ? { camera_bearing_deg: cameraBearingDeg }
          : {}),
        ...(effectiveCapturedAt ? { captured_at: effectiveCapturedAt } : {}),
        ...(issueType ? { issue_type: issueType } : {}),
        ...(description ? { description } : {}),
      };
    }

    const data = await requestJson<CitizenReportSubmitResponse>('/reports', {
      ...options,
      method: 'POST',
      body: payload,
    });
    return validateContracts ? validateCitizenReportSubmit(data) : data;
  }

  function getReportPreviewUrl(reportId: string): string {
    return `${apiBase}/reports/${encodeURIComponent(reportId)}/preview`;
  }

  function getMaintenanceEvidenceUrl(actionId: string): string {
    return `${apiBase}/maintenance/${encodeURIComponent(actionId)}/evidence`;
  }

  async function submitRoadInspection(
    segmentId: string,
    {
      condition,
      maintenancePriority = '',
      workStatus = 'scheduled',
      scheduledDate = '',
      inspectionNotes = '',
      imageFile = null,
    }: {
      condition: Exclude<RoadCondition, 'grey'>;
      maintenancePriority?: '' | MaintenancePriority;
      workStatus?: WorkStatus;
      scheduledDate?: string;
      inspectionNotes?: string;
      imageFile?: File | Blob | null;
    },
    options: GisRequestOptions = {}
  ) {
    validateImageUpload(imageFile);
    let body: FormData | Record<string, unknown>;
    if (imageFile && typeof FormData !== 'undefined') {
      const form = new FormData();
      form.set('condition', condition);
      if (maintenancePriority) form.set('maintenance_priority', maintenancePriority);
      if (workStatus) form.set('work_status', workStatus);
      if (scheduledDate) form.set('scheduled_date', scheduledDate);
      if (inspectionNotes) form.set('inspection_notes', inspectionNotes);
      form.set('image', imageFile);
      body = form;
    } else {
      body = {
        condition,
        ...(maintenancePriority ? { maintenance_priority: maintenancePriority } : {}),
        work_status: workStatus,
        ...(scheduledDate ? { scheduled_date: scheduledDate } : {}),
        inspection_notes: inspectionNotes,
      };
    }

    return requestJson<{
      segment_id: string;
      condition: RoadCondition;
      assessment_status: string;
      maintenance_priority: MaintenancePriority;
      maintenance_priority_score: number | null;
      action?: MaintenanceActionItem;
    }>(`/road-segments/${encodeURIComponent(segmentId)}/inspections`, {
      ...options,
      method: 'POST',
      body,
    });
  }

  async function updateRoadMaintenance(
    segmentId: string,
    {
      workStatus,
      maintenancePriority = '',
      assignedEngineerCode = '',
      scheduledDate = '',
      inspectionNotes = '',
    }: {
      workStatus: WorkStatus;
      maintenancePriority?: '' | MaintenancePriority;
      assignedEngineerCode?: string;
      scheduledDate?: string;
      inspectionNotes?: string;
    },
    options: GisRequestOptions = {}
  ) {
    return requestJson<{
      segment_id: string;
      condition: RoadCondition;
      maintenance_priority: MaintenancePriority;
      action?: MaintenanceActionItem;
    }>(`/road-segments/${encodeURIComponent(segmentId)}/maintenance`, {
      ...options,
      method: 'PATCH',
      body: {
        work_status: workStatus,
        ...(maintenancePriority ? { maintenance_priority: maintenancePriority } : {}),
        ...(assignedEngineerCode ? { assigned_engineer_code: assignedEngineerCode } : {}),
        ...(scheduledDate ? { scheduled_date: scheduledDate } : {}),
        inspection_notes: inspectionNotes,
      },
    });
  }

  async function fetchMaintenanceQueue(
    {
      workStatus = '',
      limit = 25,
      offset = 0,
    }: {
      workStatus?: '' | WorkStatus;
      limit?: number;
      offset?: number;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<MaintenanceQueueResponse> {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (workStatus) params.set('work_status', workStatus);
    return requestJson<MaintenanceQueueResponse>(`/gis/maintenance?${params.toString()}`, options);
  }

  async function fetchJurisdictionReports(
    { limit = 25, offset = 0 }: { limit?: number; offset?: number } = {},
    options: GisRequestOptions = {}
  ) {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return requestJson<{
      items: Array<Record<string, unknown>>;
      limit: number;
      offset: number;
      authorized_jurisdiction?: string;
    }>(`/gis/reports?${params.toString()}`, options);
  }

  async function fetchGisSummary(
    {
      regionId = '',
      stateId = '',
      districtId = '',
      bbox = '',
    }: {
      regionId?: string;
      stateId?: string;
      districtId?: string;
      bbox?: BoundingBoxTuple | string;
    } = {},
    options: GisRequestOptions = {}
  ): Promise<GisSummaryResponse> {
    const params = new URLSearchParams();
    if (regionId) params.set('region_id', regionId);
    if (stateId) params.set('state_id', stateId);
    if (districtId) params.set('district_id', districtId);
    if (bbox) params.set('bbox', Array.isArray(bbox) ? bbox.join(',') : bbox);
    const qs = params.toString();
    const data = await requestJson<GisSummaryResponse>(`/gis/summary${qs ? `?${qs}` : ''}`, options);
    return validateContracts ? validateGisSummary(data) : data;
  }

  async function fetchNationalOverview(
    options: GisRequestOptions = {}
  ): Promise<NationalOverviewResponse> {
    const data = await requestJson<NationalOverviewResponse>('/gis/national-overview', options);
    return validateContracts ? validateNationalOverview(data) : data;
  }

  function buildVectorTileUrl({
    condition = '',
    highway = '',
    priority = '',
    networkLayer = 'motorable',
    cacheBuster = '',
  }: {
    condition?: string;
    highway?: string;
    priority?: string;
    networkLayer?: string;
    cacheBuster?: string | number;
  } = {}): string {
    const params = new URLSearchParams({ network_layer: networkLayer });
    if (condition) params.set('condition', condition);
    if (highway) params.set('highway', highway);
    if (priority) params.set('priority', priority);
    if (cacheBuster !== '' && cacheBuster !== null && cacheBuster !== undefined && Number(cacheBuster) !== 0) {
      params.set('v', String(cacheBuster));
    }
    return `${apiBase}/gis/tiles/{z}/{x}/{y}.mvt?${params.toString()}`;
  }

  return {
    baseUrl: apiBase,
    fetchParentRoads,
    fetchParentRoadDetail,
    fetchParentRoadSegments,
    fetchRegions,
    fetchRegionDetail,
    fetchRegionChildren,
    fetchRoadSegmentsBbox,
    searchRoadSegments,
    fetchRoadSegmentsByIds,
    fetchGisCoverage,
    fetchRoadSegmentDetail,
    fetchSegmentReports,
    submitCitizenReport,
    getReportPreviewUrl,
    getMaintenanceEvidenceUrl,
    submitRoadInspection,
    updateRoadMaintenance,
    fetchMaintenanceQueue,
    fetchJurisdictionReports,
    fetchGisSummary,
    fetchNationalOverview,
    buildVectorTileUrl,
  };
}

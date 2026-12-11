/**
 * Shared TypeScript & Runtime Data Contracts for SRAMS GIS (v1.0.0).
 *
 * Uses strictly erasable TypeScript syntax so Node v24+, Vite, and standard `tsc`
 * all consume this single file directly without code generation or contract drift.
 */

export const SRAMS_GIS_CONTRACT_VERSION = '1.0.0';

export const ROAD_CONDITIONS = ['green', 'yellow', 'red', 'grey'] as const;
export type RoadCondition = (typeof ROAD_CONDITIONS)[number];

export const MAINTENANCE_PRIORITIES = ['critical', 'high', 'medium', 'low', 'unassessed'] as const;
export type MaintenancePriority = (typeof MAINTENANCE_PRIORITIES)[number];

export const ADMIN_REGION_TYPES = [
  'country',
  'state',
  'union_territory',
  'district',
  'subdistrict',
  'municipality',
] as const;
export type AdminRegionType = (typeof ADMIN_REGION_TYPES)[number];

export const REGION_INTELLIGENCE_TIERS = {
  ACTIVE: 'active',
  PARTIAL: 'partial',
  AWAITING_ACTIVATION: 'awaiting_activation',
  CONTEXT_ONLY: 'context_only',
} as const;
export type RegionIntelligenceTier =
  (typeof REGION_INTELLIGENCE_TIERS)[keyof typeof REGION_INTELLIGENCE_TIERS];

export const COVERAGE_STATES = {
  MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE: 'MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE',
  MAP_AVAILABLE_SRANS_DATA_UNAVAILABLE: 'MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE',
  ROAD_IMPORTED_UNVERIFIED: 'ROAD_IMPORTED_UNVERIFIED',
  ROAD_ASSESSED_GREEN: 'ROAD_ASSESSED_GREEN',
  ROAD_ASSESSED_YELLOW: 'ROAD_ASSESSED_YELLOW',
  ROAD_ASSESSED_RED: 'ROAD_ASSESSED_RED',
} as const;
export type CoverageDisplayState =
  | 'MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE'
  | 'ROAD_IMPORTED_UNVERIFIED'
  | 'ROAD_ASSESSED_GREEN'
  | 'ROAD_ASSESSED_YELLOW'
  | 'ROAD_ASSESSED_RED';

export type TileProviderMode = 'primary' | 'config_fallback' | 'runtime_fallback' | 'unavailable';
export type SearchMode = 'civilian_location_aware' | 'administrator_jurisdiction';
export const WORK_STATUSES = ['reported', 'scheduled', 'in_progress', 'completed'] as const;
export type WorkStatus = (typeof WORK_STATUSES)[number];
export const CITIZEN_ISSUE_TYPES = [
  'pothole',
  'surface_crack',
  'waterlogging',
  'rutting',
  'shoulder_damage',
  'other',
] as const;
export type CitizenIssueType = (typeof CITIZEN_ISSUE_TYPES)[number];
export type AuthRoleType = 'administration' | 'civil_engineer';

/**
 * Explicit cross-platform authentication status matrix so web and Android clients remain truthful
 * about which user portals use persisted DB authentication vs anonymous public workflows.
 */
export const AUTH_ROLE_CAPABILITIES = {
  ADMINISTRATION: {
    status: 'implemented' as const,
    endpoints: [
      '/api/departments/login',
      '/api/departments/me',
      '/api/departments/logout',
      '/api/departments/engineers',
      '/api/v1/road-segments/{id}/maintenance',
    ],
    enforcesJurisdictionSearch: true,
    note: 'Authenticates registered Department Administrators via scrypt + HMAC tokens with server-side token revocation and engineer provisioning.',
  },
  CIVIL_ENGINEER: {
    status: 'implemented' as const,
    endpoints: [
      '/api/engineers/login',
      '/api/engineers/me',
      '/api/engineers/logout',
      '/api/v1/road-segments/{id}/inspections',
      '/api/v1/road-segments/{id}/maintenance',
    ],
    enforcesJurisdictionSearch: true,
    note: 'Authenticates department-provisioned Municipal Civil Engineers with field inspection verification and repair tracking.',
  },
  CITIZEN: {
    status: 'public_map_and_anonymous_reporting' as const,
    endpoints: ['/api/v1/road-segments/search', '/api/v1/reports'],
    enforcesJurisdictionSearch: false,
    note: 'No citizen login/account endpoints; public map search & geotagged photo reporting operate anonymously with EXIF stripping.',
  },
} as const;

export type BoundingBoxTuple = [minLon: number, minLat: number, maxLon: number, maxLat: number];
export type LonLatTuple = [lon: number, lat: number];

export interface ApiErrorDetail {
  code: string;
  message: string;
  fields?: Record<string, string>;
}

export interface ApiEnvelope<T> {
  success: boolean;
  data?: T;
  error?: ApiErrorDetail;
}

export interface GeoJsonGeometry {
  type: 'Point' | 'MultiPoint' | 'LineString' | 'MultiLineString' | 'Polygon' | 'MultiPolygon';
  coordinates: unknown;
}

export interface AdminRegionSummary {
  region_id: string;
  name: string;
  region_type: AdminRegionType;
  admin_level: number | null;
  parent_region_id: string | null;
  country_code: string;
  osm_relation_id: number | null;
  lgd_code: string | null;
  lgd_match_status: string;
  verification_status: string;
  activation_status: string;
  activated_at: string | null;
  bbox: BoundingBoxTuple;
  intelligence_tier?: RegionIntelligenceTier;
  intelligence_label?: string;
  has_active_roads?: boolean;
  active_segment_count?: number;
  active_road_length_km?: number;
  geometry?: GeoJsonGeometry;
}

export interface RegionListResponse {
  items: AdminRegionSummary[];
  limit: number;
  offset: number;
}

export interface RegionChildrenResponse {
  parent: AdminRegionSummary;
  items: AdminRegionSummary[];
}

export interface ActiveCoverageRegion {
  region_id: string;
  region_slug: string;
  region_name: string;
  region_type: AdminRegionType;
  country: string;
  state: string | null;
  coverage_status: string;
  road_geometry_available: boolean;
  assessment_available: boolean;
  segment_count: number;
  assessed_segments: number;
  total_road_length_km: number;
  source?: string;
  activated_at?: string | null;
  bbox: BoundingBoxTuple;
  geometry?: GeoJsonGeometry;
}

export interface GisCoverageResponse {
  active_regions: ActiveCoverageRegion[];
  viewport_in_coverage: boolean;
  total_active_regions: number;
}

export interface NationalHierarchyStats {
  countries: number;
  states: number;
  union_territories: number;
  states_and_union_territories: number;
  districts: number;
  subdistricts: number;
  municipalities: number;
  total_regions: number;
  verified_boundary_regions: number;
  lgd_verified_regions: number;
}

export interface NationalCoverageStats {
  activated_regions_count: number;
  awaiting_activation_regions_count: number;
  activated_municipalities_count: number;
  awaiting_activation_municipalities_count: number;
  states_with_active_intelligence: number;
  districts_with_active_intelligence: number;
  geographic_availability_states_pct: number;
  geographic_availability_states_denominator: number;
  geographic_verified_boundaries_pct: number;
  geographic_verified_boundaries_denominator: number;
  intelligence_coverage_municipalities_pct: number;
  intelligence_coverage_municipalities_denominator: number;
  intelligence_coverage_states_pct: number;
  intelligence_coverage_states_denominator: number;
}

export interface NationalRoadsStats {
  total_imported_segments: number;
  total_monitored_length_km: number;
  assessed_segments: number;
  unverified_segments: number;
  green_segments: number;
  yellow_segments: number;
  red_segments: number;
  total_reports: number;
}

export interface StateCoverageSummary {
  region_id: string;
  name: string;
  region_type: 'state' | 'union_territory';
  lgd_code: string | null;
  lgd_match_status: string;
  verification_status: string;
  activation_status: string;
  intelligence_tier: RegionIntelligenceTier;
  intelligence_label: string;
  has_active_roads: boolean;
  active_segment_count: number;
  active_road_length_km: number;
  district_count: number;
  bbox: BoundingBoxTuple;
}

export interface NationalOverviewActiveRegion {
  region_id: string;
  name: string;
  region_type: AdminRegionType;
  active_segment_count: number;
  active_road_length_km: number;
  bbox: BoundingBoxTuple;
}

export interface NationalOverviewResponse {
  hierarchy: NationalHierarchyStats;
  coverage: NationalCoverageStats;
  roads: NationalRoadsStats;
  active_regions: NationalOverviewActiveRegion[];
  states_summary: StateCoverageSummary[];
}

export interface GisSummaryResponse {
  total_segments: number;
  total_road_length_km: number;
  assessed_segments: number;
  unverified_segments: number;
  green_segments: number;
  yellow_segments: number;
  red_segments: number;
  high_priority_segments: number;
  total_reports: number;
}

export type SearchStatus =
  | 'matches_found'
  | 'region_mapped_no_imported_roads'
  | 'no_matching_roads_in_db';

export type SearchScope =
  | 'national'
  | 'explicit_location'
  | 'explicit_region_filter'
  | 'administrator_jurisdiction';

export interface RoadAssessmentSummary {
  assessed_segments: number;
  unassessed_segments: number;
  total_segments: number;
  status: 'assessed' | 'partially_assessed' | 'unassessed';
}

export interface SearchLocationContext {
  query: string;
  matched: boolean;
  region_id?: string | null;
  region_name?: string | null;
  region_type?: AdminRegionType | string | null;
  activation_status?: string | null;
  region_ids?: string[];
  has_imported_roads?: boolean;
}

export interface RoadSearchPortion {
  bbox: BoundingBoxTuple;
  center: LonLatTuple;
  segment_count: number;
  segment_ids: string[];
}

export interface RoadSearchResultItem {
  result_type?: 'corridor' | 'segment';
  segment_id: string;
  representative_segment_id?: string;
  segment_ids?: string[];
  segment_count?: number;
  total_length_m?: number;
  road_name: string | null;
  display_title?: string;
  alt_name?: string | null;
  name_mr?: string | null;
  road_ref?: string | null;
  ref_old?: string | null;
  int_ref?: string | null;
  highway: string;
  condition: RoadCondition;
  assessment_status?: string;
  condition_counts?: Record<RoadCondition, number>;
  maintenance_priority: MaintenancePriority;
  segment_length_m: number;
  bbox: BoundingBoxTuple;
  portions?: RoadSearchPortion[];
  has_disconnected_portions?: boolean;
  center: LonLatTuple;
  distance_km: number | null;
  state_region_id: string | null;
  district_region_id: string | null;
  municipality_region_id: string | null;
  state_name: string | null;
  district_name: string | null;
  municipality_name: string | null;
  locality: string | null;
  primary_osm_way_id: number;
  road_exists_in_db?: boolean;
  jurisdiction_active?: boolean;
  jurisdiction_status?: string;
  srams_intelligence_available: boolean;
  assessment_available?: boolean;
  assessment_summary?: RoadAssessmentSummary;
  matched_via?: string[];
}

export interface RoadSearchResponse {
  items: RoadSearchResultItem[];
  total_groups: number;
  limit: number;
  offset: number;
  group_by: 'corridor' | 'segment';
  search_mode: SearchMode;
  search_status?: SearchStatus;
  search_scope?: SearchScope;
  location_context?: SearchLocationContext | null;
  gps_ranking_applied?: boolean;
  gps_overridden_by_explicit_location?: boolean;
  active_region_only_filter?: boolean;
  authorized_jurisdiction?: string | null;
  authorized_region_ids?: string[];
  jurisdiction_unmapped_in_gis?: boolean;
}

export interface RoadSegmentProperties {
  segment_id: string;
  segment_key: string;
  road_name: string | null;
  road_ref: string | null;
  highway: string;
  network_layer: string;
  surface: string | null;
  lanes: number | null;
  maxspeed: string | null;
  oneway: boolean | null;
  bridge: boolean | null;
  tunnel: boolean | null;
  segment_length_m: number;
  condition: RoadCondition;
  assessment_status: string;
  report_count: number;
  maintenance_priority: MaintenancePriority;
  maintenance_priority_score: number | null;
  state_region_id: string | null;
  district_region_id: string | null;
  subdistrict_region_id: string | null;
  municipality_region_id: string | null;
  primary_osm_way_id: number;
  country_name?: string | null;
  state_name?: string | null;
  district_name?: string | null;
  subdistrict_name?: string | null;
  municipality_name?: string | null;
  jurisdiction_active?: boolean;
  jurisdiction_status?: string;
  srams_intelligence_available?: boolean;
  assessment_available?: boolean;
  name_en?: string | null;
  name_mr?: string | null;
  alt_name?: string | null;
  alt_name_mr?: string | null;
  official_name?: string | null;
  short_name?: string | null;
  loc_name?: string | null;
  old_name?: string | null;
  ref_old?: string | null;
  int_ref?: string | null;
  normalized_refs?: string | null;
  last_assessed_at?: string | null;
  geometry_version?: number;
  active?: boolean;
}

export interface RoadSegmentFeature {
  type: 'Feature';
  id: string;
  geometry: GeoJsonGeometry;
  properties: RoadSegmentProperties;
}

export interface RoadSegmentFeatureCollection {
  type: 'FeatureCollection';
  features: RoadSegmentFeature[];
  meta?: { count: number; limit: number };
}

export interface RoadAssessmentItem {
  assessment_id: string;
  condition: RoadCondition;
  assessment_status: string;
  evidence_count: number;
  unique_damage_count: number;
  priority_score: number | null;
  maintenance_priority: MaintenancePriority;
  algorithm_version: string | null;
  assessed_at: string;
}

export interface RoadSegmentSourceItem {
  osm_way_id: number;
  start_node_id: number | null;
  end_node_id: number | null;
}

export interface MaintenanceActionItem {
  action_id: string;
  segment_id?: string;
  road_name?: string | null;
  road_ref?: string | null;
  highway?: string;
  actor_role: AuthRoleType | string;
  actor_id: string;
  previous_condition: RoadCondition | null;
  new_condition: RoadCondition;
  previous_priority: MaintenancePriority | null;
  new_priority: MaintenancePriority;
  work_status: WorkStatus;
  assigned_engineer_code?: string | null;
  scheduled_date?: string | null;
  inspection_notes: string | null;
  evidence_redacted_key?: string | null;
  evidence_privacy_status?: string | null;
  created_at: string | null;
}

export interface MaintenanceQueueResponse {
  items: MaintenanceActionItem[];
  total: number;
  limit: number;
  offset: number;
  authorized_jurisdiction?: string | null;
}

export interface AiDetectionItem {
  detection_id?: string;
  damage_type: string;
  severity: string;
  confidence: number;
  bounding_box?: Record<string, unknown> | string | null;
  model_version: string;
  created_at?: string | null;
}

export interface RhiFactorItem {
  key: string;
  label: string;
  raw_value: string | number;
  weight: number;
  impact: number;
  data_status: string;
}

export interface RhiBreakdown {
  algorithm_version: string;
  rhi_score: number | null;
  rhi_grade: string;
  condition: RoadCondition;
  assessment_status: string;
  priority_score: number | null;
  maintenance_priority: MaintenancePriority;
  evidence_classification: string;
  verified_by_engineer: boolean;
  ai_detection_count: number;
  citizen_report_count: number;
  unique_damage_groups: number;
  factors: RhiFactorItem[];
}

export interface RoadSegmentDetailResponse {
  segment: RoadSegmentFeature;
  assessments: RoadAssessmentItem[];
  sources: RoadSegmentSourceItem[];
  maintenance_actions?: MaintenanceActionItem[];
  rhi?: RhiBreakdown;
}

export interface CitizenReportSubmitResponse {
  report_id: string;
  segment_id: string | null;
  matching_status: string;
  processing_status?: string;
  match_distance_m: number | null;
  issue_type?: CitizenIssueType | string;
  duplicate_group_id: string;
  duplicate_of_report_id: string | null;
  privacy_status: string;
  faces_detected?: number;
  plates_detected?: number;
  processed_image_storage_key: string | null;
  ai_status?: string;
  ai_backend?: string | null;
  ai_model_version?: string;
  ai_inference_ms?: number;
  ai_detections?: AiDetectionItem[];
}

export interface CivilEngineerAccount {
  engineer_id: string;
  engineer_code: string;
  department_id: string;
  full_name: string;
  email: string;
  designation: string;
  assigned_region_ids: string[];
  status: string;
  created_at: string | null;
}

export interface CivilEngineerPrincipal {
  role_type: 'civil_engineer';
  engineer_id: string;
  engineer_code: string;
  full_name: string;
  email: string;
  designation: string;
  role: string;
  department_id: string;
  department_name: string;
  state_code: string;
  state_name: string;
  district_id: string;
  district_name: string;
  governing_body_id: string;
  governing_body_name: string;
  governing_body_type: string;
  scope_level: string;
  authorized_region_ids: string[];
}

export interface CitizenReportItem {
  report_id: string;
  segment_id?: string | null;
  latitude: number;
  longitude: number;
  location_accuracy_m: number | null;
  issue_type?: CitizenIssueType | string | null;
  ai_detections?: AiDetectionItem[];
  description?: string | null;
  matching_status: string;
  processing_status: string;
  privacy_status: string;
  faces_detected?: number;
  plates_detected?: number;
  processed_image_storage_key: string | null;
  duplicate_group_id: string | null;
  duplicate_of_report_id: string | null;
  submitted_at: string;
  captured_at: string | null;
}

export interface SegmentReportsResponse {
  segment_id: string;
  items: CitizenReportItem[];
  limit: number;
  offset: number;
}

export interface TileProviderConfig {
  providerId: string;
  providerLabel: string;
  url: string;
  attribution: string;
  maxZoom: number;
  minZoom: number;
  tileSize: number;
  zoomOffset: number;
  crossOrigin: boolean;
  isFallbackProvider: boolean;
  configWarning: string;
}

export interface TileRuntimeState {
  primaryConfig: TileProviderConfig;
  fallbackConfig: TileProviderConfig;
  activeConfig: TileProviderConfig;
  mode: TileProviderMode;
  primaryErrorCount: number;
  fallbackErrorCount: number;
  manualRetriesUsed: number;
  tileLoadCount: number;
  fallbackReason: string;
  statusMessage: string;
}

export type TileRuntimeEvent =
  | { type: 'TILE_LOAD' }
  | { type: 'TILE_ERROR' }
  | { type: 'MANUAL_RETRY_PRIMARY' };

export interface DepartmentAdminPrincipal {
  role_type?: 'administration';
  department_id: string;
  administration_id: string;
  role: string;
  admin_number: number;
  department_name: string;
  state_code: string;
  state_name: string;
  district_id: string;
  district_name: string;
  governing_body_id: string;
  governing_body_name: string;
  governing_body_type: string;
  scope_level: string;
  authorized_region_ids: string[];
}

export type StaffAuthPrincipal = DepartmentAdminPrincipal | CivilEngineerPrincipal;

export interface DepartmentAuthSession {
  token: string;
  tokenType?: 'Bearer';
  expiresIn: number;
  principal: DepartmentAdminPrincipal;
}

export interface StaffAuthSession {
  token: string;
  tokenType?: 'Bearer';
  expiresIn: number;
  principal: StaffAuthPrincipal;
}

export interface MvtAdminRegionProperties {
  region_id: string;
  name: string;
  region_type: AdminRegionType;
  lgd_code: string;
  lgd_match_status: string;
  verification_status: string;
  activation_status: string;
  intelligence_tier: RegionIntelligenceTier;
  has_active_roads: boolean;
  active_segment_count: number;
}

export interface MvtRoadFeatureProperties {
  segment_id?: string;
  osm_way_id?: number;
  road_name: string;
  highway: string;
  condition: RoadCondition;
  assessment_status?: string;
  maintenance_priority?: MaintenancePriority;
  segment_length_m: number;
  report_count: number;
}

export class ContractValidationError extends Error {
  public readonly contractName: string;

  constructor(contractName: string, message: string) {
    super(`[${contractName}] ${message}`);
    this.name = 'ContractValidationError';
    this.contractName = contractName;
  }
}

function assertObject(val: unknown, name: string): Record<string, unknown> {
  if (!val || typeof val !== 'object' || Array.isArray(val)) {
    throw new ContractValidationError(name, 'Expected non-null object payload.');
  }
  return val as Record<string, unknown>;
}

function assertHasKeys(obj: Record<string, unknown>, keys: readonly string[], name: string): void {
  for (const k of keys) {
    if (!(k in obj)) {
      throw new ContractValidationError(name, `Missing required contract field "${k}".`);
    }
  }
}

export function assertBoundingBox(bbox: unknown, name = 'BoundingBox'): BoundingBoxTuple {
  if (!Array.isArray(bbox) || bbox.length !== 4 || bbox.some((n) => typeof n !== 'number' || !Number.isFinite(n))) {
    throw new ContractValidationError(name, 'Expected numeric 4-tuple [minLon, minLat, maxLon, maxLat].');
  }
  return bbox as BoundingBoxTuple;
}

export function validateNationalOverview(payload: unknown): NationalOverviewResponse {
  const obj = assertObject(payload, 'NationalOverviewResponse');
  assertHasKeys(
    obj,
    ['hierarchy', 'coverage', 'roads', 'active_regions', 'states_summary'],
    'NationalOverviewResponse'
  );
  const hierarchy = assertObject(obj.hierarchy, 'NationalHierarchyStats');
  assertHasKeys(
    hierarchy,
    [
      'countries',
      'states',
      'union_territories',
      'states_and_union_territories',
      'districts',
      'subdistricts',
      'municipalities',
      'total_regions',
      'verified_boundary_regions',
      'lgd_verified_regions',
    ],
    'NationalHierarchyStats'
  );
  const coverage = assertObject(obj.coverage, 'NationalCoverageStats');
  assertHasKeys(
    coverage,
    [
      'activated_municipalities_count',
      'awaiting_activation_municipalities_count',
      'geographic_availability_states_pct',
      'geographic_availability_states_denominator',
      'intelligence_coverage_municipalities_pct',
      'intelligence_coverage_municipalities_denominator',
    ],
    'NationalCoverageStats'
  );
  assertObject(obj.roads, 'NationalRoadsStats');
  if (!Array.isArray(obj.active_regions) || !Array.isArray(obj.states_summary)) {
    throw new ContractValidationError(
      'NationalOverviewResponse',
      'active_regions and states_summary must be arrays.'
    );
  }
  return payload as NationalOverviewResponse;
}

export function validateGisCoverage(payload: unknown): GisCoverageResponse {
  const obj = assertObject(payload, 'GisCoverageResponse');
  assertHasKeys(obj, ['active_regions', 'viewport_in_coverage', 'total_active_regions'], 'GisCoverageResponse');
  if (!Array.isArray(obj.active_regions)) {
    throw new ContractValidationError('GisCoverageResponse', 'active_regions must be an array.');
  }
  for (const reg of obj.active_regions) {
    const r = assertObject(reg, 'ActiveCoverageRegion');
    assertHasKeys(r, ['region_id', 'region_name', 'coverage_status', 'bbox'], 'ActiveCoverageRegion');
    assertBoundingBox(r.bbox, 'ActiveCoverageRegion.bbox');
  }
  return payload as GisCoverageResponse;
}

export function validateRoadSearchResponse(payload: unknown): RoadSearchResponse {
  const obj = assertObject(payload, 'RoadSearchResponse');
  assertHasKeys(obj, ['items', 'total_groups', 'limit', 'offset', 'group_by'], 'RoadSearchResponse');
  if (!Array.isArray(obj.items)) {
    throw new ContractValidationError('RoadSearchResponse', 'items must be an array.');
  }
  return payload as RoadSearchResponse;
}

export function validateGisSummary(payload: unknown): GisSummaryResponse {
  const obj = assertObject(payload, 'GisSummaryResponse');
  assertHasKeys(
    obj,
    [
      'total_segments',
      'total_road_length_km',
      'assessed_segments',
      'unverified_segments',
      'green_segments',
      'yellow_segments',
      'red_segments',
      'high_priority_segments',
      'total_reports',
    ],
    'GisSummaryResponse'
  );
  return payload as GisSummaryResponse;
}

export function validateDepartmentPrincipal(payload: unknown): DepartmentAdminPrincipal {
  const obj = assertObject(payload, 'DepartmentAdminPrincipal');
  assertHasKeys(
    obj,
    [
      'department_id',
      'administration_id',
      'role',
      'department_name',
      'governing_body_name',
      'scope_level',
      'authorized_region_ids',
    ],
    'DepartmentAdminPrincipal'
  );
  if (!Array.isArray(obj.authorized_region_ids)) {
    throw new ContractValidationError('DepartmentAdminPrincipal', 'authorized_region_ids must be an array.');
  }
  return payload as DepartmentAdminPrincipal;
}

export function validateCivilEngineerPrincipal(payload: unknown): CivilEngineerPrincipal {
  const obj = assertObject(payload, 'CivilEngineerPrincipal');
  assertHasKeys(
    obj,
    [
      'engineer_id',
      'engineer_code',
      'full_name',
      'email',
      'department_id',
      'governing_body_name',
      'scope_level',
      'authorized_region_ids',
    ],
    'CivilEngineerPrincipal'
  );
  if (!Array.isArray(obj.authorized_region_ids)) {
    throw new ContractValidationError('CivilEngineerPrincipal', 'authorized_region_ids must be an array.');
  }
  return payload as CivilEngineerPrincipal;
}

export function validateCitizenReportSubmit(payload: unknown): CitizenReportSubmitResponse {
  const obj = assertObject(payload, 'CitizenReportSubmitResponse');
  assertHasKeys(
    obj,
    ['report_id', 'matching_status', 'privacy_status', 'duplicate_group_id'],
    'CitizenReportSubmitResponse'
  );
  return payload as CitizenReportSubmitResponse;
}

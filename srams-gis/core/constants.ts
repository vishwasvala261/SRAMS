import {
  ADMIN_REGION_TYPES,
  AUTH_ROLE_CAPABILITIES,
  CITIZEN_ISSUE_TYPES,
  COVERAGE_STATES,
  MAINTENANCE_PRIORITIES,
  REGION_INTELLIGENCE_TIERS,
  ROAD_CONDITIONS,
  SRAMS_GIS_CONTRACT_VERSION,
  WORK_STATUSES,
} from '../contracts/index.ts';
import type {
  ActiveCoverageRegion,
  AdminRegionSummary,
  BoundingBoxTuple,
  CitizenIssueType,
  CoverageDisplayState,
  MaintenancePriority,
  RegionIntelligenceTier,
  RoadCondition,
  RoadSegmentFeature,
  WorkStatus,
} from '../contracts/index.ts';

export {
  ADMIN_REGION_TYPES,
  AUTH_ROLE_CAPABILITIES,
  CITIZEN_ISSUE_TYPES,
  COVERAGE_STATES,
  MAINTENANCE_PRIORITIES,
  REGION_INTELLIGENCE_TIERS,
  ROAD_CONDITIONS,
  SRAMS_GIS_CONTRACT_VERSION,
  WORK_STATUSES,
};

export const MAX_IMAGE_UPLOAD_BYTES = 10 * 1024 * 1024;

export const CITIZEN_ISSUE_TYPE_META: ReadonlyArray<{ value: CitizenIssueType; label: string }> = [
  { value: 'pothole', label: 'Pothole / Depression' },
  { value: 'surface_crack', label: 'Surface Crack / Alligator Cracking' },
  { value: 'waterlogging', label: 'Waterlogging / Drainage Failure' },
  { value: 'rutting', label: 'Wheel Rutting / Settlement' },
  { value: 'shoulder_damage', label: 'Road Shoulder / Edge Erosion' },
  { value: 'other', label: 'Other Road Hazard' },
];

export const INDIA_CENTER: readonly [number, number] = [22.3511, 78.6677];
export const INDIA_INITIAL_ZOOM = 5;
export const INDIA_BOUNDS: readonly [readonly [number, number], readonly [number, number]] = [
  [5.5, 67.0],
  [38.0, 98.5],
];

export const REGION_ACTIVATION_COLORS: Record<RegionIntelligenceTier, string> = {
  active: '#15803D',
  partial: '#0F766E',
  awaiting_activation: '#D97706',
  context_only: '#64748B',
};

export const REGION_ACTIVATION_META: ReadonlyArray<{
  key: RegionIntelligenceTier;
  label: string;
  color: string;
  desc: string;
}> = [
  {
    key: 'active',
    label: 'Active SRAMS Municipality',
    color: REGION_ACTIVATION_COLORS.active,
    desc: 'OSM road network imported & monitored locally',
  },
  {
    key: 'partial',
    label: 'Partial Regional Coverage',
    color: REGION_ACTIVATION_COLORS.partial,
    desc: 'State or district containing activated municipality',
  },
  {
    key: 'awaiting_activation',
    label: 'Mapped Boundary (Awaiting Activation)',
    color: REGION_ACTIVATION_COLORS.awaiting_activation,
    desc: 'Verified boundary/LGD match; no SRAMS road data imported yet',
  },
  {
    key: 'context_only',
    label: 'Geographic Context Only',
    color: REGION_ACTIVATION_COLORS.context_only,
    desc: 'Unactivated administrative boundary context',
  },
];

export const DEFAULT_OSM_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
export const DEFAULT_OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors';

export const CONDITION_COLORS: Record<RoadCondition, string> = {
  green: '#16A34A',
  yellow: '#EAB308',
  red: '#DC2626',
  grey: '#6B7280',
};

export const CONDITION_META: ReadonlyArray<{
  key: RoadCondition;
  label: string;
  color: string;
  desc: string;
}> = [
  { key: 'green', label: 'Good Condition', color: CONDITION_COLORS.green, desc: 'Verified low distress' },
  { key: 'yellow', label: 'Moderate Damage', color: CONDITION_COLORS.yellow, desc: 'Preventive repair advised' },
  { key: 'red', label: 'Severe Damage', color: CONDITION_COLORS.red, desc: 'Critical / urgent hazard' },
  { key: 'grey', label: 'Unverified', color: CONDITION_COLORS.grey, desc: 'Insufficient inspection evidence' },
];

export const HIGHWAY_FILTER_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: '', label: 'All Road Classes (Zoom-Tiered)' },
  { value: 'motorway,motorway_link', label: 'Motorways' },
  { value: 'trunk,trunk_link', label: 'Trunk / National Highways' },
  { value: 'primary,primary_link', label: 'Primary Roads' },
  { value: 'secondary,secondary_link', label: 'Secondary Roads' },
  { value: 'tertiary,tertiary_link', label: 'Tertiary Roads' },
  { value: 'residential,living_street', label: 'Residential & Local Streets' },
  { value: 'unclassified,service,road', label: 'Unclassified & Service Roads' },
];

export const MAINTENANCE_PRIORITY_OPTIONS: ReadonlyArray<{ value: '' | MaintenancePriority; label: string }> = [
  { value: '', label: 'All Maintenance Priorities' },
  { value: 'critical', label: 'Critical Priority' },
  { value: 'high', label: 'High Priority' },
  { value: 'medium', label: 'Medium Priority' },
  { value: 'low', label: 'Low Priority' },
];

export const WORK_STATUS_META: Record<WorkStatus, { label: string; color: string }> = {
  reported: { label: 'Reported / Open', color: '#64748B' },
  scheduled: { label: 'Repair Scheduled', color: '#D97706' },
  in_progress: { label: 'Work In Progress', color: '#2563EB' },
  completed: { label: 'Completed', color: '#16A34A' },
};

export function formatInactiveSelectionNotice(
  region: Pick<AdminRegionSummary, 'name' | 'region_type'> | null | undefined
): string {
  if (!region) return '';
  const typeLabel = String(region.region_type || 'region').replace('_', ' ');
  return `${region.name} (${typeLabel}) has a mapped administrative boundary, but SRAMS road intelligence is not yet activated here. No local road segments or assessments are implied by external map tiles.`;
}

export function formatCoverageNotice(
  activeRegions: ReadonlyArray<Pick<ActiveCoverageRegion, 'region_name'>> = []
): string {
  const names = Array.isArray(activeRegions)
    ? activeRegions.map((r) => r?.region_name).filter(Boolean)
    : [];
  if (names.length > 0) {
    return `Map available. SRAMS road intelligence is currently activated for ${names.join(', ')}.`;
  }
  return 'Map available. SRAMS road intelligence is not yet activated in this viewport.';
}

export function resolveCoverageDisplayState({
  viewportInCoverage,
  selectedSegment,
}: {
  viewportInCoverage?: boolean;
  selectedSegment?: Pick<RoadSegmentFeature, 'properties'> | null;
}): CoverageDisplayState {
  if (selectedSegment?.properties) {
    const cond = String(selectedSegment.properties.condition || 'grey').toLowerCase();
    if (cond === 'green') return COVERAGE_STATES.ROAD_ASSESSED_GREEN;
    if (cond === 'yellow') return COVERAGE_STATES.ROAD_ASSESSED_YELLOW;
    if (cond === 'red') return COVERAGE_STATES.ROAD_ASSESSED_RED;
    return COVERAGE_STATES.ROAD_IMPORTED_UNVERIFIED;
  }
  if (viewportInCoverage) {
    return COVERAGE_STATES.ROAD_IMPORTED_UNVERIFIED;
  }
  return COVERAGE_STATES.MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE;
}

export const NEUTRAL_UNVERIFIED_STROKE = '#94A3B8';

export function calculateZoomWeight(zoom: number): number {
  if (zoom <= 6) return 1.4;
  if (zoom <= 9) return 1.8;
  if (zoom <= 12) return 2.2;
  if (zoom <= 14) return 2.8;
  return 3.6;
}

export function getRoadFeatureStyle(
  properties: { highway?: string; condition?: string; assessment_status?: string } | null | undefined,
  zoom: number
): { color: string; weight: number; opacity: number } {
  const hw = String(properties?.highway || '').toLowerCase();
  const cond = String(properties?.condition || 'grey').toLowerCase() as RoadCondition;
  const isAssessed =
    cond === 'green' ||
    cond === 'yellow' ||
    cond === 'red' ||
    (properties?.assessment_status && properties.assessment_status !== 'unverified');

  const isMajor =
    hw === 'motorway' || hw === 'motorway_link' || hw === 'trunk' || hw === 'trunk_link';
  const isPrimary = hw === 'primary' || hw === 'primary_link';
  const isCollector =
    hw === 'secondary' ||
    hw === 'secondary_link' ||
    hw === 'tertiary' ||
    hw === 'tertiary_link';
  const isService = hw === 'service' || hw === 'road' || hw === 'living_street';

  let weight: number;
  if (isMajor) {
    weight = zoom <= 6 ? 1.5 : zoom <= 9 ? 2.0 : zoom <= 12 ? 2.4 : zoom <= 14 ? 3.0 : 3.8;
  } else if (isPrimary) {
    weight = zoom <= 6 ? 1.1 : zoom <= 9 ? 1.6 : zoom <= 12 ? 2.0 : zoom <= 14 ? 2.5 : 3.2;
  } else if (isCollector) {
    weight = zoom <= 9 ? 1.2 : zoom <= 12 ? 1.5 : zoom <= 14 ? 1.9 : 2.5;
  } else if (isService) {
    weight = zoom <= 14 ? 0.7 : 1.0;
  } else {
    // Residential & unclassified streets
    weight = zoom <= 13 ? 0.9 : zoom <= 14 ? 1.2 : 1.8;
  }

  if (isAssessed && (cond === 'green' || cond === 'yellow' || cond === 'red')) {
    return {
      color: CONDITION_COLORS[cond],
      weight: Number((weight + 0.9).toFixed(2)),
      opacity: 0.94,
    };
  }

  // Unassessed / unverified roads stay visually neutral so basemap labels remain crisp
  const opacity = isMajor || isPrimary ? (zoom <= 10 ? 0.56 : 0.62) : isCollector ? 0.46 : isService ? 0.28 : 0.36;
  return {
    color: NEUTRAL_UNVERIFIED_STROKE,
    weight,
    opacity,
  };
}

export function describeZoomTier(zoom: number): string {
  if (zoom <= 6) return 'National Overview (Major Corridors)';
  if (zoom <= 9) return 'State & Regional Highway View';
  if (zoom <= 13) return 'District & City Road Network';
  return 'Street / Segment Inspection View';
}

export function bboxToLatLngBounds(
  bbox: BoundingBoxTuple | null | undefined
): [[number, number], [number, number]] | null {
  if (!Array.isArray(bbox) || bbox.length !== 4) return null;
  const [minLon, minLat, maxLon, maxLat] = bbox;
  if (![minLon, minLat, maxLon, maxLat].every(Number.isFinite)) return null;
  return [
    [minLat, minLon],
    [maxLat, maxLon],
  ];
}

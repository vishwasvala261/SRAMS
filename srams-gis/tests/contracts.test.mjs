import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  ADMIN_REGION_TYPES,
  AUTH_ROLE_CAPABILITIES,
  ContractValidationError,
  COVERAGE_STATES,
  MAINTENANCE_PRIORITIES,
  REGION_INTELLIGENCE_TIERS,
  ROAD_CONDITIONS,
  SRAMS_GIS_CONTRACT_VERSION,
  validateDepartmentPrincipal,
  validateGisCoverage,
  validateGisSummary,
  validateNationalOverview,
  validateRoadSearchResponse,
} from '../contracts/index.ts';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, '..');

test('TypeScript contracts match canonical JSON schema definitions', () => {
  const schemaPath = path.join(rootDir, 'contracts', 'schema', 'srams-gis-contracts.schema.json');
  const schema = JSON.parse(fs.readFileSync(schemaPath, 'utf8'));
  assert.equal(schema.version, SRAMS_GIS_CONTRACT_VERSION);
  assert.deepEqual([...ROAD_CONDITIONS], schema.definitions.RoadCondition.enum);
  assert.deepEqual([...MAINTENANCE_PRIORITIES], schema.definitions.MaintenancePriority.enum);
  assert.deepEqual([...ADMIN_REGION_TYPES], schema.definitions.AdminRegionType.enum);
  assert.deepEqual(
    Object.values(REGION_INTELLIGENCE_TIERS),
    schema.definitions.RegionIntelligenceTier.enum
  );
  assert.deepEqual(
    [
      COVERAGE_STATES.MAP_AVAILABLE_SRAMS_DATA_UNAVAILABLE,
      COVERAGE_STATES.ROAD_IMPORTED_UNVERIFIED,
      COVERAGE_STATES.ROAD_ASSESSED_GREEN,
      COVERAGE_STATES.ROAD_ASSESSED_YELLOW,
      COVERAGE_STATES.ROAD_ASSESSED_RED,
    ],
    schema.definitions.CoverageDisplayState.enum
  );
});

test('Kotlin contracts mirror TypeScript & JSON Schema contract types and auth capability rules', () => {
  const ktPath = path.join(
    rootDir,
    'kotlin',
    'src',
    'main',
    'kotlin',
    'com',
    'srams',
    'gis',
    'contracts',
    'SramsGisContracts.kt'
  );
  const ktSrc = fs.readFileSync(ktPath, 'utf8');

  for (const requiredSymbol of [
    'enum class RoadCondition',
    'enum class MaintenancePriority',
    'enum class AdminRegionType',
    'enum class RegionIntelligenceTier',
    'enum class CoverageDisplayState',
    'enum class TileProviderMode',
    'enum class SearchMode',
    'enum class SramsPlatformRole',
    'data class AdminRegionSummary',
    'data class ActiveCoverageRegion',
    'data class GisCoverageResponse',
    'data class NationalOverviewResponse',
    'data class GisSummaryResponse',
    'data class RoadSearchResponse',
    'data class RoadSegmentDetailResponse',
    'data class CitizenReportItem',
    'data class DepartmentAdminPrincipal',
  ]) {
    assert.ok(ktSrc.includes(requiredSymbol), `Missing Kotlin contract: ${requiredSymbol}`);
  }

  for (const tier of Object.values(REGION_INTELLIGENCE_TIERS)) {
    assert.ok(ktSrc.includes(`"${tier}"`), `Kotlin missing intelligence tier wire value ${tier}`);
  }

  // Verify auth limitations stay consistent across TS & Kotlin contracts
  assert.equal(AUTH_ROLE_CAPABILITIES.ADMINISTRATION.status, 'implemented');
  assert.equal(AUTH_ROLE_CAPABILITIES.CIVIL_ENGINEER.status, 'implemented');
  assert.equal(AUTH_ROLE_CAPABILITIES.CITIZEN.status, 'public_map_and_anonymous_reporting');
  assert.ok(ktSrc.includes('enum class WorkStatus'));
  assert.ok(ktSrc.includes('enum class CitizenIssueType'));
  assert.ok(ktSrc.includes('enum class AuthRoleType'));
  assert.ok(ktSrc.includes('enum class SearchStatus'));
  assert.ok(ktSrc.includes('data class RoadAssessmentSummary'));
  assert.ok(ktSrc.includes('data class SearchLocationContext'));
  assert.ok(ktSrc.includes('val jurisdictionActive: Boolean'));
  assert.ok(ktSrc.includes('val assessmentAvailable: Boolean'));
  assert.ok(ktSrc.includes('PUBLIC_MAP_AND_ANONYMOUS_REPORTING'));
  assert.ok(ktSrc.includes('data class CivilEngineerPrincipal'));
  assert.ok(ktSrc.includes('data class MaintenanceActionItem'));
});

test('Contract validators accept valid payloads and reject malformed contracts', () => {
  const overview = validateNationalOverview({
    hierarchy: {
      countries: 1,
      states: 28,
      union_territories: 8,
      states_and_union_territories: 36,
      districts: 789,
      subdistricts: 6627,
      municipalities: 266,
      total_regions: 7719,
      verified_boundary_regions: 747,
      lgd_verified_regions: 748,
    },
    coverage: {
      activated_regions_count: 1,
      awaiting_activation_regions_count: 7718,
      activated_municipalities_count: 1,
      awaiting_activation_municipalities_count: 265,
      states_with_active_intelligence: 1,
      districts_with_active_intelligence: 1,
      geographic_availability_states_pct: 100.0,
      geographic_availability_states_denominator: 36,
      geographic_verified_boundaries_pct: 9.68,
      geographic_verified_boundaries_denominator: 7719,
      intelligence_coverage_municipalities_pct: 0.38,
      intelligence_coverage_municipalities_denominator: 266,
      intelligence_coverage_states_pct: 2.78,
      intelligence_coverage_states_denominator: 36,
    },
    roads: {
      total_imported_segments: 132307,
      total_monitored_length_km: 7045.356,
      assessed_segments: 0,
      unverified_segments: 132307,
      green_segments: 0,
      yellow_segments: 0,
      red_segments: 0,
      total_reports: 0,
    },
    active_regions: [],
    states_summary: [],
  });
  assert.equal(overview.hierarchy.states, 28);

  const cov = validateGisCoverage({
    active_regions: [
      {
        region_id: 'reg-pmc',
        region_slug: 'pune-pmc',
        region_name: 'Pune Municipal Corporation',
        region_type: 'municipality',
        country: 'India',
        state: 'Maharashtra',
        coverage_status: 'active',
        road_geometry_available: true,
        assessment_available: true,
        segment_count: 132307,
        assessed_segments: 0,
        total_road_length_km: 7045.356,
        bbox: [73.75, 18.41, 73.98, 18.63],
      },
    ],
    viewport_in_coverage: true,
    total_active_regions: 1,
  });
  assert.equal(cov.active_regions.length, 1);

  assert.throws(
    () => validateGisCoverage({ active_regions: [{ region_id: 'bad', region_name: 'X', coverage_status: 'active', bbox: [1, 2] }], viewport_in_coverage: false, total_active_regions: 0 }),
    (err) => err instanceof ContractValidationError
  );

  validateRoadSearchResponse({
    items: [],
    total_groups: 0,
    limit: 25,
    offset: 0,
    group_by: 'corridor',
    search_mode: 'civilian_location_aware',
  });

  validateGisSummary({
    total_segments: 132307,
    total_road_length_km: 7045.356,
    assessed_segments: 0,
    unverified_segments: 132307,
    green_segments: 0,
    yellow_segments: 0,
    red_segments: 0,
    high_priority_segments: 0,
    total_reports: 0,
  });

  validateDepartmentPrincipal({
    department_id: 'MHPN000001',
    administration_id: 'ADM-0001',
    role: 'super_admin',
    admin_number: 1,
    department_name: 'Pune Road Dept',
    state_code: '27',
    state_name: 'Maharashtra',
    district_id: '490',
    district_name: 'Pune',
    governing_body_id: '251349',
    governing_body_name: 'Pune Municipal Corporation',
    governing_body_type: 'Municipal Corporation',
    scope_level: 'municipality',
    authorized_region_ids: ['reg-pmc'],
  });
});

/**
 * Thin SRAMS application wrapper over the independent `srams-gis` API client (`/api/v1/*`).
 */
import { GisApiError, createGisClient } from '../../srams-gis/core/gisClient.ts';
import { getActiveCsrfToken, getStoredAuthToken } from './authService.js';

export { GisApiError, createGisClient };

export const sramsGisClient = createGisClient({
  baseUrl: '/api/v1',
  getAuthToken: getStoredAuthToken,
  getCsrfToken: getActiveCsrfToken,
  credentials: 'include',
  validateContracts: false,
});

export const {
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
  submitRoadInspection,
  updateRoadMaintenance,
  fetchJurisdictionReports,
  fetchGisSummary,
  fetchNationalOverview,
  buildVectorTileUrl,
} = sramsGisClient;

import React, { useState } from 'react';
import { createGisClient } from '../core/gisClient.ts';

const fallbackClient = createGisClient();

export default function MapSearch({
  gisClient = null,
  selectedStateId = '',
  selectedDistrictId = '',
  selectedSubdivisionId = '',
  selectedRegionFeature = null,
  conditionFilter = '',
  highwayFilter = '',
  priorityFilter = '',
  authPrincipal = null,
  onSelectSearchResult,
  onClearRegionFilters = null,
}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [searchMeta, setSearchMeta] = useState(null);
  const [searchedOnce, setSearchedOnce] = useState(false);
  const [searching, setSearching] = useState(false);
  const [gpsLocation, setGpsLocation] = useState(null);
  const [gpsNotice, setGpsNotice] = useState('');
  const [error, setError] = useState('');

  const hasRegionFilter = Boolean(selectedStateId || selectedDistrictId || selectedSubdivisionId);

  const handleUseGps = () => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setGpsNotice('Browser GPS unavailable; rank by selected city or national scope.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setGpsLocation({ lat: pos.coords.latitude, lon: pos.coords.longitude });
        setGpsNotice(
          `GPS ranking active (${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)}).`
        );
      },
      () => {
        setGpsNotice('GPS permission denied; using national/region search without GPS bias.');
      },
      { enableHighAccuracy: false, timeout: 6000 }
    );
  };

  const handleClearGps = () => {
    setGpsLocation(null);
    setGpsNotice('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setResults([]);
      setSearchMeta(null);
      setSearchedOnce(false);
      return;
    }
    const client = gisClient || fallbackClient;
    setSearching(true);
    setError('');
    try {
      const data = await client.searchRoadSegments({
        q: trimmed,
        stateId: !selectedSubdivisionId ? selectedStateId : '',
        districtId: !selectedSubdivisionId ? selectedDistrictId : '',
        regionId: selectedSubdivisionId || '',
        condition: conditionFilter,
        highway: highwayFilter,
        priority: priorityFilter,
        lat: gpsLocation?.lat ?? null,
        lon: gpsLocation?.lon ?? null,
        limit: 12,
      });
      setResults(data.items || []);
      setSearchMeta(data);
      setSearchedOnce(true);
    } catch (err) {
      setError(err.message || 'Search failed.');
      setResults([]);
      setSearchMeta(null);
      setSearchedOnce(true);
    } finally {
      setSearching(false);
    }
  };

  const renderEmptyMessage = () => {
    if (searchMeta?.jurisdiction_unmapped_in_gis) {
      return `Authenticated jurisdiction (${searchMeta.authorized_jurisdiction}) does not yet have imported SRAMS road records.`;
    }
    if (searchMeta?.search_status === 'region_mapped_no_imported_roads') {
      const regionLabel =
        searchMeta.location_context?.region_name ||
        selectedRegionFeature?.name ||
        searchMeta.location_context?.query ||
        'Selected region';
      return `${regionLabel} is geographically mapped in India's administrative hierarchy (${searchMeta.location_context?.activation_status || 'inactive'}), but has no imported SRAMS road records yet. Clear location filters to search across currently imported records (132,307 segments in Pune PMC).`;
    }
    if (hasRegionFilter && selectedRegionFeature && !selectedRegionFeature.has_active_roads) {
      return `No matching imported road records inside ${selectedRegionFeature.name}. Clear the region filter to search across all imported GIS records nationwide.`;
    }
    const locName = searchMeta?.location_context?.query;
    return `No matching road records found in the imported GIS database${
      locName ? ` for "${locName}"` : ''
    }. External map roads visible on basemap tiles outside imported areas are not stored as SRAMS road records.`;
  };

  return (
    <div className="gis-card">
      <h3 className="gis-card-title">Search Imported SRAMS Roads</h3>
      <p className="gis-card-hint">
        {authPrincipal
          ? `Authenticated ${authPrincipal.role_type === 'civil_engineer' ? 'engineer' : 'admin'} scope: ${authPrincipal.governing_body_name}. Queries enforce server-side jurisdiction bounds.`
          : 'Search highways, road names, aliases, or add a city (e.g. "NH 48", "FC Road, Pune", "MG Road, Bengaluru"). Uses GPS only as a non-restrictive ranking hint.'}
      </p>

      {!authPrincipal && (
        <div className="gis-scope-banner">
          <span>
            Scope:{' '}
            <strong>
              {hasRegionFilter
                ? selectedRegionFeature?.name || 'Filtered Region'
                : 'All Imported Roads (India)'}
            </strong>
          </span>
          {hasRegionFilter && typeof onClearRegionFilters === 'function' && (
            <button type="button" className="gis-btn-inline" onClick={onClearRegionFilters}>
              Clear Region Filter
            </button>
          )}
        </div>
      )}

      <form className="gis-search-form" onSubmit={handleSubmit}>
        <input
          type="text"
          className="gis-input"
          placeholder="NH 48, FC Road, MG Road Bengaluru, Way ID..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button type="submit" className="gis-btn gis-btn-primary gis-btn-sm" disabled={searching}>
          {searching ? 'Searching...' : 'Find'}
        </button>
      </form>

      {!authPrincipal && (
        <div style={{ marginTop: '0.45rem', display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap' }}>
          <button type="button" className="gis-btn-inline" onClick={handleUseGps}>
            {gpsLocation ? 'Refresh GPS' : 'Prioritize Near My GPS'}
          </button>
          {gpsLocation && (
            <button type="button" className="gis-btn-inline" onClick={handleClearGps}>
              Clear GPS
            </button>
          )}
          {gpsNotice && <span className="gis-muted-note" style={{ fontSize: '0.75rem' }}>{gpsNotice}</span>}
        </div>
      )}

      {searchMeta?.gps_overridden_by_explicit_location && (
        <p className="gis-muted-note" style={{ marginTop: '0.35rem', fontSize: '0.75rem' }}>
          Explicit location filter selected — GPS ranking priority overridden.
        </p>
      )}

      {error && <p className="gis-field-error">{error}</p>}

      {searchedOnce && !searching && !error && results.length === 0 && (
        <p className="gis-muted-note" style={{ marginTop: '0.65rem' }}>
          {renderEmptyMessage()}
        </p>
      )}

      {results.length > 0 && (
        <ul className="gis-search-results">
          {results.map((item) => {
            const lenText =
              Number(item.segment_length_m) >= 1000
                ? `${(Number(item.segment_length_m) / 1000).toFixed(2)} km`
                : `${Math.round(Number(item.segment_length_m) || 0)} m`;
            const areaLabel = [item.locality || item.municipality_name, item.district_name, item.state_name]
              .filter(Boolean)
              .filter((v, idx, arr) => arr.indexOf(v) === idx)
              .join(' • ');
            const isJurisActive =
              item.jurisdiction_active !== undefined
                ? Boolean(item.jurisdiction_active)
                : Boolean(item.srams_intelligence_available);
            const isAssessed = Boolean(item.assessment_available);
            return (
              <li key={item.segment_id}>
                <button
                  type="button"
                  className="gis-search-hit"
                  onClick={() => onSelectSearchResult(item)}
                >
                  <div className="hit-top">
                    <strong>
                      {item.display_title || item.road_name || item.road_ref || `Way #${item.primary_osm_way_id}`}
                    </strong>
                    <span className={`cond-badge cond-${item.condition}`}>
                      {isAssessed ? item.condition.toUpperCase() : 'UNASSESSED'}
                    </span>
                  </div>
                  {(item.alt_name || item.name_mr) && (
                    <div className="hit-meta" style={{ fontSize: '0.78rem', opacity: 0.9 }}>
                      <span>{[item.alt_name, item.name_mr].filter(Boolean).join(' · ')}</span>
                    </div>
                  )}
                  <div className="hit-meta">
                    <span className={`gis-badge-pill ${isJurisActive ? 'gis-badge-active' : 'gis-badge-inactive'}`}>
                      {isJurisActive ? 'SRAMS Active' : 'Imported Only (Inactive)'}
                    </span>
                    <span>{item.highway}</span>
                    {item.segment_count > 1 && <span>{item.segment_count} segments</span>}
                    <span>{lenText}</span>
                    {item.distance_km != null && <span>{item.distance_km} km away</span>}
                    {areaLabel && <span>{areaLabel}</span>}
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

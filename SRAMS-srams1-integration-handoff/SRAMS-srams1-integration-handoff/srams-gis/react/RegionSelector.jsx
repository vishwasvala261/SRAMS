import React from 'react';

function formatTierTag(reg) {
  if (reg?.intelligence_tier === 'active') return ' [SRAMS Active]';
  if (reg?.intelligence_tier === 'partial') return ' [Contains Active Area]';
  if (reg?.intelligence_tier === 'awaiting_activation') return ' [Mapped]';
  return '';
}

export default function RegionSelector({
  states = [],
  districts = [],
  subdivisions = [],
  selectedStateId = '',
  selectedDistrictId = '',
  selectedSubdivisionId = '',
  loadingRegions = false,
  onSelectState,
  onSelectDistrict,
  onSelectSubdivision,
}) {
  return (
    <div className="gis-card">
      <h3 className="gis-card-title">National Region Navigation</h3>
      <p className="gis-card-hint">
        India &rarr; State / UT &rarr; District &rarr; City / Subdistrict
      </p>

      <div className="gis-filter-stack">
        <label className="gis-field-label">
          <span>State / Union Territory</span>
          <select
            className="gis-input"
            value={selectedStateId}
            disabled={loadingRegions}
            onChange={(e) => onSelectState(e.target.value)}
          >
            <option value="">All India ({states.length} mapped)</option>
            {states.map((s) => (
              <option key={s.region_id} value={s.region_id}>
                {s.name}
                {s.lgd_code ? ` (LGD ${s.lgd_code})` : ''}
                {formatTierTag(s)}
              </option>
            ))}
          </select>
        </label>

        <label className="gis-field-label">
          <span>District</span>
          <select
            className="gis-input"
            value={selectedDistrictId}
            disabled={!selectedStateId || districts.length === 0}
            onChange={(e) => onSelectDistrict(e.target.value)}
          >
            <option value="">
              {!selectedStateId
                ? 'Select State / UT first'
                : districts.length === 0
                ? 'No mapped OSM districts'
                : `All Districts (${districts.length})`}
            </option>
            {districts.map((d) => (
              <option key={d.region_id} value={d.region_id}>
                {d.name}
                {formatTierTag(d)}
              </option>
            ))}
          </select>
        </label>

        {subdivisions.length > 0 && (
          <label className="gis-field-label">
            <span>Subdistrict / Municipality</span>
            <select
              className="gis-input"
              value={selectedSubdivisionId}
              onChange={(e) => onSelectSubdivision(e.target.value)}
            >
              <option value="">All Subdivisions ({subdivisions.length})</option>
              {subdivisions.map((sub) => (
                <option key={sub.region_id} value={sub.region_id}>
                  {sub.name}
                  {formatTierTag(sub)}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
    </div>
  );
}

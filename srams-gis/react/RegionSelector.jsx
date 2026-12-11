import React from 'react';

function formatTierTag(reg) {
  if (reg?.intelligence_tier === 'active') return ' [SRAMS Active]';
  if (reg?.intelligence_tier === 'partial') return ' [Contains Active Area]';
  if (reg?.intelligence_tier === 'awaiting_activation') return ' [Mapped]';
  return '';
}

const REGION_TYPE_LABELS = {
  state: 'State',
  union_territory: 'Union Territory',
  district: 'District',
  subdistrict: 'Subdistrict',
  taluka: 'Taluka',
  tehsil: 'Tehsil',
  municipality: 'Municipality',
  municipal_corporation: 'Municipal Corporation',
  municipal_council: 'Municipal Council',
  nagar_panchayat: 'Nagar Panchayat',
  gram_panchayat: 'Gram Panchayat',
  ward: 'Ward',
  village: 'Village',
};

function levelLabel(regions, parent) {
  if (!parent) return 'State / Union Territory';
  const types = [...new Set((regions || []).map((region) => region.region_type).filter(Boolean))];
  if (types.length === 1) return REGION_TYPE_LABELS[types[0]] || 'Administrative Region';
  return `Administrative area under ${parent.name}`;
}

export default function RegionSelector({
  regionLevels = [],
  selectedRegionPath = [],
  loadingRegions = false,
  loadingRegionLevel = -1,
  onSelectRegionLevel,
}) {
  return (
    <div className="gis-card">
      <h3 className="gis-card-title">National Region Navigation</h3>
      <p className="gis-card-hint">
        Select a region, then follow the administrative children available in its verified hierarchy.
      </p>

      <div className="gis-filter-stack">
        {regionLevels.map((regions, index) => {
          const parent = selectedRegionPath[index - 1] || null;
          const label = levelLabel(regions, parent);
          const selectedId = selectedRegionPath[index]?.region_id || '';
          const isRoot = index === 0;
          const disabled = isRoot ? loadingRegions : !parent || regions.length === 0;
          return (
            <label className="gis-field-label" key={`${parent?.region_id || 'india'}-${index}`}>
              <span>{label}</span>
              <select
                className="gis-input"
                value={selectedId}
                disabled={disabled}
                onChange={(event) => onSelectRegionLevel?.(index, event.target.value)}
              >
                <option value="">
                  {isRoot
                    ? `All India (${regions.length} mapped)`
                    : `All ${label}s (${regions.length})`}
                </option>
                {regions.map((region) => (
                  <option key={region.region_id} value={region.region_id}>
                    {region.name}
                    {region.lgd_code ? ` (LGD ${region.lgd_code})` : ''}
                    {formatTierTag(region)}
                  </option>
                ))}
              </select>
            </label>
          );
        })}
        {loadingRegionLevel >= 0 && (
          <span className="gis-field-hint" role="status">Loading available administrative children…</span>
        )}
      </div>
    </div>
  );
}

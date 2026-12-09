import React from 'react';
import { AdminUiIcon } from '../Icons.jsx';
import SearchableSelect from './SearchableSelect.jsx';

export default function JurisdictionDetails({
  data,
  errors,
  states,
  districts,
  governingBodyTypes,
  governingBodies,
  loading,
  fetchErrors,
  onRetry,
  onSelect
}) {
  const isDistrictDisabled = !data.stateCode || Boolean(fetchErrors.states);
  const isGoverningBodyDisabled =
    !data.stateCode ||
    !data.districtCode ||
    !data.governingBodyType ||
    Boolean(fetchErrors.districts);

  const hasEmptyDistricts =
    Boolean(data.stateCode) &&
    !loading.districts &&
    !fetchErrors.districts &&
    districts.length === 0;

  const hasEmptyGoverningBodies =
    Boolean(data.stateCode && data.districtCode && data.governingBodyType) &&
    !loading.bodies &&
    !fetchErrors.bodies &&
    governingBodies.length === 0;

  return (
    <div className="reg-step-panel">
      <div className="reg-panel-header">gi
        <div>
          <span className="reg-panel-eyebrow">Step 1 of 3 &mdash; Administrative Boundary</span>
          <h2 className="reg-panel-title">Jurisdiction Details</h2>
          <p className="reg-panel-desc">
            Identify the state, district, and civic governing authority under which this road
            infrastructure department operates.
          </p>
        </div>
      </div>

      <div className="row g-3 g-md-4">
        {/* Dropdown 1: State */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-state" className="form-label">
            State <span className="required-mark">*</span>
          </label>
          <SearchableSelect
            id="reg-state"
            value={data.stateCode}
            options={states}
            placeholder="Select State"
            loadingText="Loading states..."
            emptyText="No states available."
            searchPlaceholder="Search state or union territory..."
            isLoading={loading.states}
            disabled={Boolean(fetchErrors.states)}
            hasError={Boolean(errors.state || fetchErrors.states)}
            onSelect={(option) => onSelect('state', option)}
          />
          {fetchErrors.states ? (
            <div className="field-error-row" role="alert">
              <span className="field-error">
                <AdminUiIcon name="alert" size={14} />
                <span>{fetchErrors.states}</span>
              </span>
              <button
                type="button"
                className="retry-inline-btn"
                onClick={() => onRetry('states')}
              >
                Retry
              </button>
            </div>
          ) : errors.state ? (
            <p id="err-state" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.state}</span>
            </p>
          ) : (
            <span className="field-hint">Select the state or union territory jurisdiction.</span>
          )}
        </div>

        {/* Dropdown 2: District */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-district" className="form-label">
            District <span className="required-mark">*</span>
          </label>
          <SearchableSelect
            id="reg-district"
            value={data.districtCode}
            options={districts}
            placeholder={isDistrictDisabled ? 'Select State first' : 'Select District'}
            loadingText="Loading districts..."
            emptyText="No districts available."
            searchPlaceholder="Search district..."
            isLoading={loading.districts}
            disabled={isDistrictDisabled || Boolean(fetchErrors.districts)}
            hasError={Boolean(errors.district || fetchErrors.districts)}
            onSelect={(option) => onSelect('district', option)}
          />
          {fetchErrors.districts ? (
            <div className="field-error-row" role="alert">
              <span className="field-error">
                <AdminUiIcon name="alert" size={14} />
                <span>{fetchErrors.districts}</span>
              </span>
              <button
                type="button"
                className="retry-inline-btn"
                onClick={() => onRetry('districts')}
              >
                Retry
              </button>
            </div>
          ) : errors.district ? (
            <p id="err-district" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.district}</span>
            </p>
          ) : hasEmptyDistricts ? (
            <span className="field-hint">No districts available for the selected state.</span>
          ) : (
            <span className="field-hint">Filtered dynamically by selected state.</span>
          )}
        </div>

        {/* Dropdown 3: Governing Body Type */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-body-type" className="form-label">
            Governing Body Type <span className="required-mark">*</span>
          </label>
          <SearchableSelect
            id="reg-body-type"
            value={data.governingBodyType}
            options={governingBodyTypes}
            placeholder="Select Governing Body Type"
            loadingText="Loading categories..."
            emptyText="No categories available."
            isLoading={loading.bodyTypes}
            disabled={Boolean(fetchErrors.bodyTypes)}
            hasError={Boolean(errors.governingBodyType || fetchErrors.bodyTypes)}
            enableSearchThreshold={10}
            onSelect={(option) => onSelect('governingBodyType', option)}
          />
          {fetchErrors.bodyTypes ? (
            <div className="field-error-row" role="alert">
              <span className="field-error">
                <AdminUiIcon name="alert" size={14} />
                <span>{fetchErrors.bodyTypes}</span>
              </span>
              <button
                type="button"
                className="retry-inline-btn"
                onClick={() => onRetry('bodyTypes')}
              >
                Retry
              </button>
            </div>
          ) : errors.governingBodyType ? (
            <p id="err-body-type" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.governingBodyType}</span>
            </p>
          ) : (
            <span className="field-hint">Urban or rural local governing body classification.</span>
          )}
        </div>

        {/* Dropdown 4: Governing Body Name */}
        <div className="col-12 col-md-6 form-field">
          <label htmlFor="reg-body-name" className="form-label">
            Governing Body Name <span className="required-mark">*</span>
          </label>
          <SearchableSelect
            id="reg-body-name"
            value={data.governingBodyCode}
            options={governingBodies}
            placeholder={
              isGoverningBodyDisabled
                ? 'Select District & Governing Body Type first'
                : 'Select Governing Body Name'
            }
            loadingText="Loading governing bodies..."
            emptyText="No governing bodies available."
            searchPlaceholder="Search governing body..."
            isLoading={loading.bodies}
            disabled={isGoverningBodyDisabled || Boolean(fetchErrors.bodies) || hasEmptyGoverningBodies}
            hasError={Boolean(errors.governingBodyName || fetchErrors.bodies)}
            onSelect={(option) => onSelect('governingBodyName', option)}
          />
          {fetchErrors.bodies ? (
            <div className="field-error-row" role="alert">
              <span className="field-error">
                <AdminUiIcon name="alert" size={14} />
                <span>{fetchErrors.bodies}</span>
              </span>
              <button
                type="button"
                className="retry-inline-btn"
                onClick={() => onRetry('bodies')}
              >
                Retry
              </button>
            </div>
          ) : errors.governingBodyName ? (
            <p id="err-body-name" className="field-error" role="alert">
              <AdminUiIcon name="alert" size={14} />
              <span>{errors.governingBodyName}</span>
            </p>
          ) : hasEmptyGoverningBodies ? (
            <span className="field-empty-notice" role="status">
              No {data.governingBodyTypeLabel || 'governing bodies'} registered in {data.district}.
              Please select another governing body type or district.
            </span>
          ) : (
            <span className="field-hint">
              Populated dynamically based on district and governing body category.
            </span>
          )}
        </div>
      </div>

      {data.governingBodyName && (
        <div className="jurisdiction-preview-box" aria-live="polite">
          <span className="preview-label">Selected Administrative Jurisdiction</span>
          <p className="preview-value">
            <strong>{data.governingBodyName}</strong>
            {data.governingBodyCode ? ` (Code: ${data.governingBodyCode})` : ''} &bull;{' '}
            {data.governingBodyTypeLabel || data.governingBodyType} &bull; {data.district},{' '}
            {data.state}
          </p>
        </div>
      )}
    </div>
  );
}

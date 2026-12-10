import React, { useCallback, useEffect, useRef, useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { SramsLogoIcon, AdminUiIcon } from '../../components/Icons.jsx';
import { RouteLink } from '../../router.jsx';
import RegistrationProgress from '../../components/admin/RegistrationProgress.jsx';
import JurisdictionDetails from '../../components/admin/JurisdictionDetails.jsx';
import DepartmentDetails from '../../components/admin/DepartmentDetails.jsx';
import CredentialDetails from '../../components/admin/CredentialDetails.jsx';
import RegistrationSuccess from '../../components/admin/RegistrationSuccess.jsx';
import {
  clearLocationCache,
  fetchDistricts,
  fetchGoverningBodies,
  fetchGoverningBodyTypes,
  fetchStates
} from '../../services/locationService.js';
import {
  checkMunicipalBodyAvailability,
  registerDepartment
} from '../../services/registrationService.js';

const WIZARD_STEPS = [
  {
    number: 1,
    title: 'Jurisdiction Details',
    subtitle: 'State, district & civic authority'
  },
  {
    number: 2,
    title: 'Department Details',
    subtitle: 'Unit name & nodal officer contact'
  },
  {
    number: 3,
    title: 'Create Credentials',
    subtitle: 'Security password & final review'
  }
];

export const INITIAL_FORM_STATE = {
  jurisdiction: {
    stateCode: '',
    state: '',
    districtCode: '',
    district: '',
    governingBodyType: '',
    governingBodyTypeLabel: '',
    governingBodyCode: '',
    governingBodyName: ''
  },
  department: {
    departmentName: '',
    headOfficer: '',
    officialEmail: '',
    contactNumber: ''
  },
  credentials: {
    password: '',
    confirmPassword: ''
  }
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function validatePhone(rawPhone) {
  const trimmed = rawPhone.trim();
  if (!trimmed) return false;
  if (!/^[+\d][\d\s\-()]{8,17}$/.test(trimmed)) {
    return false;
  }
  const digitsOnly = trimmed.replace(/\D/g, '');
  if (trimmed.startsWith('+91')) {
    return digitsOnly.length === 12;
  }
  return digitsOnly.length >= 10 && digitsOnly.length <= 12;
}

export function applyJurisdictionSelection(prevJurisdiction, field, option) {
  const code = option?.code || '';
  const name = option?.name || '';

  if (field === 'state') {
    if (prevJurisdiction.stateCode === code) {
      return prevJurisdiction;
    }
    return {
      ...prevJurisdiction,
      stateCode: code,
      state: name,
      districtCode: '',
      district: '',
      governingBodyCode: '',
      governingBodyName: ''
    };
  }

  if (field === 'district') {
    if (prevJurisdiction.districtCode === code) {
      return prevJurisdiction;
    }
    return {
      ...prevJurisdiction,
      districtCode: code,
      district: name,
      governingBodyCode: '',
      governingBodyName: ''
    };
  }

  if (field === 'governingBodyType') {
    if (prevJurisdiction.governingBodyType === code) {
      return prevJurisdiction;
    }
    return {
      ...prevJurisdiction,
      governingBodyType: code,
      governingBodyTypeLabel: name,
      governingBodyCode: '',
      governingBodyName: ''
    };
  }

  if (field === 'governingBodyName') {
    return {
      ...prevJurisdiction,
      governingBodyCode: code,
      governingBodyName: name
    };
  }

  return prevJurisdiction;
}

export function validateStepData(stepNumber, formData) {
  const stepErrors = {};

  if (stepNumber === 1) {
    const {
      state,
      stateCode,
      district,
      districtCode,
      governingBodyType,
      governingBodyName,
      governingBodyCode
    } = formData.jurisdiction;

    if (!state || (stateCode !== undefined && !stateCode && !state)) {
      stepErrors.state = 'Please select a State.';
    }
    if (!district || (districtCode !== undefined && !districtCode && !district)) {
      stepErrors.district = 'Please select a District.';
    }
    if (!governingBodyType) {
      stepErrors.governingBodyType = 'Please select a Governing Body Type.';
    }
    if (!governingBodyName || (governingBodyCode !== undefined && !governingBodyCode && !governingBodyName)) {
      stepErrors.governingBodyName = 'Please select a Governing Body Name.';
    }
  }

  if (stepNumber === 2) {
    const { departmentName, headOfficer, officialEmail, contactNumber } = formData.department;

    if (!departmentName.trim() || departmentName.trim().length < 3) {
      stepErrors.departmentName =
        'Please enter a valid Department Name (minimum 3 characters).';
    }

    if (!headOfficer.trim() || headOfficer.trim().length < 3) {
      stepErrors.headOfficer =
        'Please enter the Department Head Officer name (minimum 3 characters).';
    }

    if (!officialEmail.trim()) {
      stepErrors.officialEmail = 'Official Email Address is required.';
    } else if (!EMAIL_PATTERN.test(officialEmail.trim())) {
      stepErrors.officialEmail = 'Please enter a valid official email address.';
    }

    if (!contactNumber.trim()) {
      stepErrors.contactNumber = 'Department Contact Number is required.';
    } else if (!validatePhone(contactNumber)) {
      stepErrors.contactNumber =
        'Please enter a valid 10-digit mobile or STD landline contact number.';
    }
  }

  if (stepNumber === 3) {
    const { password, confirmPassword } = formData.credentials;

    if (!password) {
      stepErrors.password = 'Please create an administrator password.';
    } else if (password.length < 8) {
      stepErrors.password = 'Password must be at least 8 characters long.';
    }

    if (!confirmPassword) {
      stepErrors.confirmPassword = 'Please confirm your password.';
    } else if (password !== confirmPassword) {
      stepErrors.confirmPassword = 'Passwords do not match. Please re-enter carefully.';
    }
  }

  return stepErrors;
}

export default function DepartmentRegistration() {
  const [currentStep, setCurrentStep] = useState(1);
  const [formData, setFormData] = useState(INITIAL_FORM_STATE);
  const [errors, setErrors] = useState({});
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [registrationResult, setRegistrationResult] = useState(null);
  const submittingRef = useRef(false); // synchronous guard against double-clicks

  // Dynamically fetched directory collections
  const [states, setStates] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [governingBodyTypes, setGoverningBodyTypes] = useState([]);
  const [governingBodies, setGoverningBodies] = useState([]);

  const [loading, setLoading] = useState({
    states: true,
    districts: false,
    bodyTypes: true,
    bodies: false
  });

  const [fetchErrors, setFetchErrors] = useState({
    states: '',
    districts: '',
    bodyTypes: '',
    bodies: ''
  });

  const [retryTokens, setRetryTokens] = useState({
    states: 0,
    districts: 0,
    bodyTypes: 0,
    bodies: 0
  });

  // Load States
  useEffect(() => {
    let active = true;
    setLoading((prev) => ({ ...prev, states: true }));
    setFetchErrors((prev) => ({ ...prev, states: '' }));

    fetchStates()
      .then((items) => {
        if (active) setStates(items);
      })
      .catch((err) => {
        if (active) {
          setFetchErrors((prev) => ({
            ...prev,
            states: err.message || 'Unable to load states. Please try again.'
          }));
        }
      })
      .finally(() => {
        if (active) setLoading((prev) => ({ ...prev, states: false }));
      });

    return () => {
      active = false;
    };
  }, [retryTokens.states]);

  // Load Governing Body Types
  useEffect(() => {
    let active = true;
    setLoading((prev) => ({ ...prev, bodyTypes: true }));
    setFetchErrors((prev) => ({ ...prev, bodyTypes: '' }));

    fetchGoverningBodyTypes()
      .then((items) => {
        if (active) setGoverningBodyTypes(items);
      })
      .catch((err) => {
        if (active) {
          setFetchErrors((prev) => ({
            ...prev,
            bodyTypes: err.message || 'Unable to load categories. Please try again.'
          }));
        }
      })
      .finally(() => {
        if (active) setLoading((prev) => ({ ...prev, bodyTypes: false }));
      });

    return () => {
      active = false;
    };
  }, [retryTokens.bodyTypes]);

  // Load Districts when State changes
  useEffect(() => {
    const { stateCode } = formData.jurisdiction;
    if (!stateCode) {
      setDistricts([]);
      setFetchErrors((prev) => ({ ...prev, districts: '' }));
      setLoading((prev) => ({ ...prev, districts: false }));
      return undefined;
    }

    let active = true;
    setLoading((prev) => ({ ...prev, districts: true }));
    setFetchErrors((prev) => ({ ...prev, districts: '' }));

    fetchDistricts(stateCode)
      .then((items) => {
        if (active) setDistricts(items);
      })
      .catch((err) => {
        if (active) {
          setDistricts([]);
          setFetchErrors((prev) => ({
            ...prev,
            districts: err.message || 'Unable to load districts. Please try again.'
          }));
        }
      })
      .finally(() => {
        if (active) setLoading((prev) => ({ ...prev, districts: false }));
      });

    return () => {
      active = false;
    };
  }, [formData.jurisdiction.stateCode, retryTokens.districts]);

  // Load Governing Bodies when State, District, or Governing Body Type changes
  useEffect(() => {
    const { stateCode, districtCode, governingBodyType } = formData.jurisdiction;
    if (!stateCode || !districtCode || !governingBodyType) {
      setGoverningBodies([]);
      setFetchErrors((prev) => ({ ...prev, bodies: '' }));
      setLoading((prev) => ({ ...prev, bodies: false }));
      return undefined;
    }

    let active = true;
    setLoading((prev) => ({ ...prev, bodies: true }));
    setFetchErrors((prev) => ({ ...prev, bodies: '' }));

    fetchGoverningBodies({
      stateCode,
      districtCode,
      bodyType: governingBodyType
    })
      .then((items) => {
        if (active) setGoverningBodies(items);
      })
      .catch((err) => {
        if (active) {
          setGoverningBodies([]);
          setFetchErrors((prev) => ({
            ...prev,
            bodies: err.message || 'Unable to load governing bodies. Please try again.'
          }));
        }
      })
      .finally(() => {
        if (active) setLoading((prev) => ({ ...prev, bodies: false }));
      });

    return () => {
      active = false;
    };
  }, [
    formData.jurisdiction.stateCode,
    formData.jurisdiction.districtCode,
    formData.jurisdiction.governingBodyType,
    retryTokens.bodies
  ]);

  const handleRetryDirectory = useCallback((scope) => {
    clearLocationCache(scope);
    setRetryTokens((prev) => ({ ...prev, [scope]: (prev[scope] || 0) + 1 }));
  }, []);

  const handleJurisdictionSelect = (field, option) => {
    setSubmitError('');
    setFormData((prev) => ({
      ...prev,
      jurisdiction: applyJurisdictionSelection(prev.jurisdiction, field, option)
    }));

    setErrors((prev) => {
      const nextErrors = { ...prev, [field]: '' };
      if (field === 'state') {
        nextErrors.district = '';
        nextErrors.governingBodyName = '';
      } else if (field === 'district' || field === 'governingBodyType') {
        nextErrors.governingBodyName = '';
      }
      return nextErrors;
    });

    if (field === 'governingBodyName') {
      const nextJurisdiction = applyJurisdictionSelection(formData.jurisdiction, field, option);
      checkMunicipalBodyAvailability(nextJurisdiction).then(({ exists, message }) => {
        if (exists) {
          setErrors((prev) => ({
            ...prev,
            governingBodyName:
              message ||
              'This municipal body is already registered with SRAMS. Please contact the existing registered department if you require assistance.'
          }));
        }
      });
    }
  };

  const handleDepartmentChange = (field, value) => {
    setSubmitError('');
    setFormData((prev) => ({
      ...prev,
      department: {
        ...prev.department,
        [field]: value
      }
    }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: '' }));
    }
  };

  const handleCredentialChange = (field, value) => {
    setSubmitError('');
    setFormData((prev) => ({
      ...prev,
      credentials: {
        ...prev.credentials,
        [field]: value
      }
    }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: '' }));
    }
  };

  const validateStep = (stepNumber) => {
    const stepErrors = validateStepData(stepNumber, formData);
    setErrors(stepErrors);
    return Object.keys(stepErrors).length === 0;
  };

  const handleNext = async () => {
    if (!validateStep(currentStep)) {
      return;
    }
    if (currentStep === 1) {
      const { exists, message } = await checkMunicipalBodyAvailability(formData.jurisdiction);
      if (exists) {
        setErrors((prev) => ({
          ...prev,
          governingBodyName:
            message ||
            'This municipal body is already registered with SRAMS. Please contact the existing registered department if you require assistance.'
        }));
        return;
      }
    }
    setCurrentStep((prev) => Math.min(prev + 1, 3));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handlePrevious = () => {
    setErrors({});
    setCurrentStep((prev) => Math.max(prev - 1, 1));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleJumpToStep = (targetStep) => {
    if (targetStep < currentStep) {
      setErrors({});
      setCurrentStep(targetStep);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (submittingRef.current) {
      return; // a submission is already in flight
    }
    if (!validateStep(1)) {
      setCurrentStep(1);
      return;
    }
    if (!validateStep(2)) {
      setCurrentStep(2);
      return;
    }
    if (!validateStep(3)) {
      return;
    }

    submittingRef.current = true;
    setIsSubmitting(true);
    setSubmitError('');

    try {
      // Resolves only after the backend has committed the registration to the database.
      const result = await registerDepartment(formData);
      setRegistrationResult(result);
      // The password is no longer needed in the browser once registration is confirmed.
      setFormData((prev) => ({ ...prev, credentials: { password: '', confirmPassword: '' } }));
      setIsSubmitted(true);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      if (err.fieldErrors && Object.keys(err.fieldErrors).length > 0) {
        setErrors(err.fieldErrors);
        if (err.step && err.step < 3) {
          setCurrentStep(err.step);
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
      }
      setSubmitError(err.message || 'Unable to complete registration. Please try again.');
    } finally {
      submittingRef.current = false;
      setIsSubmitting(false);
    }
  };

  const handleResetRegistration = () => {
    setFormData(INITIAL_FORM_STATE);
    setErrors({});
    setSubmitError('');
    setRegistrationResult(null);
    setCurrentStep(1);
    setIsSubmitted(false);
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />

      <main className="admin-main">
        {/* Institutional Page Banner */}
        <section className="admin-banner">
          <div className="container">
            <nav className="breadcrumb" aria-label="Breadcrumb">
              <RouteLink to="/">Home</RouteLink>
              <span aria-hidden="true">/</span>
              <span>Administration</span>
              <span aria-hidden="true">/</span>
              <span aria-current="page">Department Registration</span>
            </nav>

            <div className="admin-banner-row">
              <div className="admin-banner-title-group">
                <div className="admin-emblem">
                  <AdminUiIcon name="department" size={26} />
                </div>
                <div>
                  <span className="admin-module-tag">SRAMS Administration Onboarding</span>
                  <h1 className="admin-page-title">Department Registration Portal</h1>
                  <p className="admin-page-subtitle">
                    Register a municipal road engineering department or public works division to
                    manage road inventories, inspections, and maintenance workflows on SRAMS.
                  </p>
                </div>
              </div>

              <div className="admin-banner-links">
                <span className="already-registered-label">Already registered?</span>
                <RouteLink to="/admin/login" className="btn btn-outline btn-sm">
                  Administration Login
                </RouteLink>
              </div>
            </div>
          </div>
        </section>

        {/* Registration Content */}
        <section className="admin-content-section">
          <div className="container admin-wizard-container">
            {!isSubmitted ? (
              <>
                <RegistrationProgress
                  steps={WIZARD_STEPS}
                  currentStep={currentStep}
                  onStepSelect={handleJumpToStep}
                />

                <form className="reg-wizard-card" onSubmit={handleSubmit} noValidate>
                  {submitError && (
                    <div className="login-alert-banner reg-submit-alert" role="alert" aria-live="assertive">
                      <AdminUiIcon name="alert" size={18} />
                      <span>{submitError}</span>
                    </div>
                  )}

                  {currentStep === 1 && (
                    <JurisdictionDetails
                      data={formData.jurisdiction}
                      errors={errors}
                      states={states}
                      districts={districts}
                      governingBodyTypes={governingBodyTypes}
                      governingBodies={governingBodies}
                      loading={loading}
                      fetchErrors={fetchErrors}
                      onRetry={handleRetryDirectory}
                      onSelect={handleJurisdictionSelect}
                    />
                  )}

                  {currentStep === 2 && (
                    <DepartmentDetails
                      data={formData.department}
                      errors={errors}
                      onChange={handleDepartmentChange}
                    />
                  )}

                  {currentStep === 3 && (
                    <CredentialDetails
                      data={formData.credentials}
                      jurisdiction={formData.jurisdiction}
                      department={formData.department}
                      errors={errors}
                      onChange={handleCredentialChange}
                      onEditStep={handleJumpToStep}
                    />
                  )}

                  {/* Wizard Footer Actions */}
                  <div className="reg-wizard-footer">
                    <div className="wizard-footer-left">
                      {currentStep > 1 ? (
                        <button
                          type="button"
                          className="btn btn-outline"
                          onClick={handlePrevious}
                          disabled={isSubmitting}
                        >
                          <AdminUiIcon name="arrow-left" size={16} />
                          <span>Previous Step</span>
                        </button>
                      ) : (
                        <RouteLink to="/" className="btn btn-outline">
                          <AdminUiIcon name="arrow-left" size={16} />
                          <span>Back to Homepage</span>
                        </RouteLink>
                      )}
                    </div>

                    <div className="wizard-footer-right">
                      {currentStep < 3 ? (
                        <button
                          type="button"
                          className="btn btn-primary"
                          onClick={handleNext}
                        >
                          <span>Next Step</span>
                          <AdminUiIcon name="arrow-right" size={16} />
                        </button>
                      ) : (
                        <button
                          type="submit"
                          className="btn btn-teal"
                          disabled={isSubmitting}
                          aria-busy={isSubmitting}
                        >
                          {isSubmitting ? (
                            <span className="inline-spinner inline-spinner-light" aria-hidden="true" />
                          ) : (
                            <AdminUiIcon name="shield" size={17} />
                          )}
                          <span>
                            {isSubmitting ? 'Submitting Registration...' : 'Review & Submit Registration'}
                          </span>
                        </button>
                      )}
                    </div>
                  </div>
                </form>
              </>
            ) : (
              <RegistrationSuccess
                result={registrationResult}
                submittedData={formData}
                onReset={handleResetRegistration}
              />
            )}
          </div>
        </section>
      </main>

      <footer className="admin-compact-footer">
        <div className="container admin-compact-footer-inner">
          <div className="admin-footer-brand">
            <SramsLogoIcon />
            <span>
              <strong>SRAMS</strong> &mdash; Municipal Administration Portal
            </span>
          </div>
          <div className="admin-footer-nav">
            <RouteLink to="/">Public Homepage</RouteLink>
            <RouteLink to="/admin/register">Department Registration</RouteLink>
            <RouteLink to="/admin/login">Administration Login</RouteLink>
          </div>
        </div>
      </footer>
    </div>
  );
}

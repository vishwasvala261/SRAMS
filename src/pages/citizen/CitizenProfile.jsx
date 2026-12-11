import React, { useState } from 'react';
import Navbar from '../../components/Navbar.jsx';
import { RouteLink, useRouter } from '../../router.jsx';
import { useCitizenAuth } from '../../context/CitizenAuthContext.jsx';
import {
  updateCitizenAccountStatus,
  updateCitizenPassword,
  updateCitizenProfile
} from '../../services/citizenService.js';

export default function CitizenProfile() {
  const { citizen, updateCitizenState, clearLocalSession } = useCitizenAuth();
  const { navigate } = useRouter();

  const [fullName, setFullName] = useState(citizen?.full_name || '');
  const [mobileNumber, setMobileNumber] = useState(citizen?.mobile_number || '');
  const [profileMsg, setProfileMsg] = useState('');
  const [profileErr, setProfileErr] = useState('');
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwMsg, setPwMsg] = useState('');
  const [pwErr, setPwErr] = useState('');
  const [savingPw, setSavingPw] = useState(false);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setProfileMsg('');
    setProfileErr('');
    setSavingProfile(true);
    try {
      const res = await updateCitizenProfile({
        full_name: fullName,
        mobile_number: mobileNumber
      });
      updateCitizenState(res.citizen);
      setProfileMsg('Profile updated successfully.');
    } catch (err) {
      setProfileErr(err?.message || 'Unable to update profile.');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwMsg('');
    setPwErr('');
    setSavingPw(true);
    try {
      await updateCitizenPassword({
        current_password: currentPassword,
        new_password: newPassword
      });
      setCurrentPassword('');
      setNewPassword('');
      setPwMsg('Password updated successfully.');
    } catch (err) {
      setPwErr(err?.message || 'Unable to update password.');
    } finally {
      setSavingPw(false);
    }
  };

  const handleDisableAccount = async () => {
    try {
      await updateCitizenAccountStatus('DISABLED');
      clearLocalSession();
      navigate('/citizen/login', { replace: true });
    } catch (err) {
      setProfileErr(err?.message || 'Unable to disable account.');
    }
  };

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container" style={{ maxWidth: '640px', margin: '0 auto' }}>
            <div className="mb-3">
              <RouteLink to="/citizen/dashboard" className="btn btn-sm btn-outline-secondary">
                &larr; Back to Dashboard
              </RouteLink>
            </div>

            <div className="admin-card mb-3" style={{ padding: '1.75rem' }}>
              <h1 style={{ fontSize: '1.4rem', marginBottom: '0.25rem' }}>Citizen Profile</h1>
              <p className="small text-muted mb-3">
                Citizen ID: <strong>{citizen?.citizen_id}</strong> &bull; Email: {citizen?.email} &bull; Status: {citizen?.account_status}
              </p>

              {profileMsg && <div className="form-alert is-success mb-3">{profileMsg}</div>}
              {profileErr && <div className="form-alert is-error mb-3">{profileErr}</div>}

              <form onSubmit={handleSaveProfile}>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-prof-name">Full Name</label>
                  <input
                    id="cit-prof-name"
                    type="text"
                    className="form-control"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-prof-mobile">Mobile Number</label>
                  <input
                    id="cit-prof-mobile"
                    type="tel"
                    className="form-control"
                    value={mobileNumber}
                    onChange={(e) => setMobileNumber(e.target.value)}
                    required
                  />
                </div>
                <button type="submit" className="btn btn-primary" disabled={savingProfile}>
                  {savingProfile ? 'Saving...' : 'Save Profile'}
                </button>
              </form>
            </div>

            <div className="admin-card mb-3" style={{ padding: '1.75rem' }}>
              <h2 style={{ fontSize: '1.2rem', marginBottom: '0.75rem' }}>Update Password</h2>
              {pwMsg && <div className="form-alert is-success mb-3">{pwMsg}</div>}
              {pwErr && <div className="form-alert is-error mb-3">{pwErr}</div>}
              <form onSubmit={handleChangePassword}>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-cur-pw">Current Password</label>
                  <input
                    id="cit-cur-pw"
                    type="password"
                    className="form-control"
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label className="form-label" htmlFor="cit-new-pw">New Password</label>
                  <input
                    id="cit-new-pw"
                    type="password"
                    className="form-control"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                  />
                </div>
                <button type="submit" className="btn btn-outline-primary" disabled={savingPw}>
                  {savingPw ? 'Updating...' : 'Update Password'}
                </button>
              </form>
            </div>

            <div className="admin-card" style={{ padding: '1.75rem' }}>
              <h2 style={{ fontSize: '1.15rem', marginBottom: '0.5rem' }}>Account Status</h2>
              <p className="small text-muted">
                Disabling your account signs you out and prevents future logins until re-activated.
              </p>
              <button type="button" className="btn btn-outline-danger btn-sm" onClick={handleDisableAccount}>
                Disable My Account
              </button>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}

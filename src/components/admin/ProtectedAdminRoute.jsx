import React, { useEffect, useState } from 'react';
import Navbar from '../Navbar.jsx';
import { useAuth } from '../../context/AuthContext.jsx';
import { useRouter } from '../../router.jsx';

export default function ProtectedAdminRoute({ children }) {
  const { status, isAuthenticated, verifySession } = useAuth();
  const { navigate } = useRouter();
  const [isVerifyingRoute, setIsVerifyingRoute] = useState(true);

  useEffect(() => {
    let active = true;
    setIsVerifyingRoute(true);

    verifySession({ silent: status === 'authenticated' }).then((verifiedUser) => {
      if (!active) return;
      setIsVerifyingRoute(false);
      if (!verifiedUser) {
        navigate('/admin/login', { replace: true });
      }
    });

    return () => {
      active = false;
    };
  }, [verifySession, navigate]);

  if (status === 'checking' || isVerifyingRoute) {
    return (
      <div className="app-shell admin-page-shell">
        <Navbar />
        <main className="admin-main">
          <section className="admin-content-section">
            <div className="container admin-placeholder-container">
              <div className="auth-checking-card" role="status" aria-live="polite">
                <span className="inline-spinner" aria-hidden="true" />
                <span>Verifying administrative session...</span>
              </div>
            </div>
          </section>
        </main>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return children;
}

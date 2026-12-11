import React, { useEffect, useState } from 'react';
import Navbar from '../Navbar.jsx';
import { useCitizenAuth } from '../../context/CitizenAuthContext.jsx';
import { useRouter } from '../../router.jsx';

export default function ProtectedCitizenRoute({ children }) {
  const { status, isAuthenticated, verifySession } = useCitizenAuth();
  const { navigate } = useRouter();
  const [isVerifyingRoute, setIsVerifyingRoute] = useState(true);

  useEffect(() => {
    let active = true;
    setIsVerifyingRoute(true);

    verifySession({ silent: status === 'authenticated' }).then((verifiedCitizen) => {
      if (!active) return;
      setIsVerifyingRoute(false);
      if (!verifiedCitizen) {
        navigate('/citizen/login', { replace: true });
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
                <span>Verifying citizen session...</span>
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

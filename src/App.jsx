import React from 'react';
import { RouterProvider, useRouter, RouteLink } from './router.jsx';
import { AuthProvider } from './context/AuthContext.jsx';
import HomePage from './pages/HomePage.jsx';
import DepartmentRegistration from './pages/admin/DepartmentRegistration.jsx';
import AdminLogin from './pages/admin/AdminLogin.jsx';
import AdminPortal from './pages/admin/AdminPortal.jsx';
import AdminDashboard from './pages/admin/AdminDashboard.jsx';
import ProtectedAdminRoute from './components/admin/ProtectedAdminRoute.jsx';
import Navbar from './components/Navbar.jsx';

function AppRoutes() {
  const { pathname } = useRouter();

  if (pathname === '/') {
    return <HomePage />;
  }

  if (pathname === '/admin/register') {
    return <DepartmentRegistration />;
  }

  if (pathname === '/admin/login') {
    return <AdminLogin />;
  }

  if (pathname === '/admin/portal' || pathname === '/admin') {
    return (
      <ProtectedAdminRoute>
        <AdminPortal />
      </ProtectedAdminRoute>
    );
  }

  if (pathname === '/admin/dashboard') {
    return (
      <ProtectedAdminRoute>
        <AdminDashboard />
      </ProtectedAdminRoute>
    );
  }

  return (
    <div className="app-shell admin-page-shell">
      <Navbar />
      <main className="admin-main">
        <section className="admin-content-section">
          <div className="container admin-placeholder-container">
            <div className="admin-placeholder-card">
              <span className="pending-pill">404 &bull; Page Not Found</span>
              <h2>Requested Page Not Found</h2>
              <p>
                The page you requested could not be found. Please check the web address or use the
                links below to return to SRAMS.
              </p>
              <div className="placeholder-actions">
                <RouteLink to="/" className="btn btn-primary">
                  Go to SRAMS Homepage
                </RouteLink>
                <RouteLink to="/admin/register" className="btn btn-outline">
                  Department Registration
                </RouteLink>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <RouterProvider>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </RouterProvider>
  );
}

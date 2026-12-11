import React from 'react';
import { RouterProvider, useRouter, RouteLink } from './router.jsx';
import { AuthProvider } from './context/AuthContext.jsx';
import { EngineerAuthProvider } from './context/EngineerAuthContext.jsx';
import { CitizenAuthProvider } from './context/CitizenAuthContext.jsx';
import { ThemeProvider } from './context/ThemeContext.jsx';
import HomePage from './pages/HomePage.jsx';
import NationalGISPage from './pages/gis/NationalGISPage.jsx';
import GisEngineerLogin from './pages/admin/EngineerLogin.jsx';
import DepartmentRegistration from './pages/admin/DepartmentRegistration.jsx';
import AdminLogin from './pages/admin/AdminLogin.jsx';
import AdminPortal from './pages/admin/AdminPortal.jsx';
import AdminDashboard from './pages/admin/AdminDashboard.jsx';
import AdminInspections from './pages/admin/AdminInspections.jsx';
import AdminInspectionDetail from './pages/admin/AdminInspectionDetail.jsx';
import AdminScheduleInspection from './pages/admin/AdminScheduleInspection.jsx';
import EngineerManagement from './pages/admin/EngineerManagement.jsx';
import EngineerLogin from './pages/engineer/EngineerLogin.jsx';
import EngineerDashboard from './pages/engineer/EngineerDashboard.jsx';
import EngineerDetails from './pages/engineer/EngineerDetails.jsx';
import EngineerInspectionDetail from './pages/engineer/EngineerInspectionDetail.jsx';
import EngineerNotifications from './pages/engineer/EngineerNotifications.jsx';
import MyInspections from './pages/engineer/MyInspections.jsx';
import MyScheduledInspections from './pages/engineer/MyScheduledInspections.jsx';
import NewInspection from './pages/engineer/NewInspection.jsx';
import NewInspectionSelection from './pages/engineer/NewInspectionSelection.jsx';
import EngineerGisWorkspacePage from './pages/engineer/EngineerGisWorkspacePage.jsx';
import ProtectedAdminRoute from './components/admin/ProtectedAdminRoute.jsx';
import ProtectedEngineerRoute from './components/engineer/ProtectedEngineerRoute.jsx';
import ProtectedCitizenRoute from './components/citizen/ProtectedCitizenRoute.jsx';
import CitizenRegister from './pages/citizen/CitizenRegister.jsx';
import CitizenLogin from './pages/citizen/CitizenLogin.jsx';
import CitizenDashboard from './pages/citizen/CitizenDashboard.jsx';
import CitizenSubmitComplaint from './pages/citizen/CitizenSubmitComplaint.jsx';
import CitizenComplaintDetail from './pages/citizen/CitizenComplaintDetail.jsx';
import CitizenProfile from './pages/citizen/CitizenProfile.jsx';
import CitizenNotifications from './pages/citizen/CitizenNotifications.jsx';
import Navbar from './components/Navbar.jsx';

function AppRoutes() {
  const { pathname } = useRouter();

  if (pathname === '/') {
    return <HomePage />;
  }

  if (pathname === '/gis') {
    return <NationalGISPage />;
  }

  if (pathname === '/gis/engineer-login') {
    return <GisEngineerLogin />;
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

  if (pathname === '/admin/engineers') {
    return (
      <ProtectedAdminRoute>
        <EngineerManagement />
      </ProtectedAdminRoute>
    );
  }

  if (pathname === '/admin/inspections/new') {
    return (
      <ProtectedAdminRoute>
        <AdminScheduleInspection />
      </ProtectedAdminRoute>
    );
  }

  if (pathname === '/admin/inspections') {
    return (
      <ProtectedAdminRoute>
        <AdminInspections />
      </ProtectedAdminRoute>
    );
  }

  if (pathname.startsWith('/admin/inspections/')) {
    const rawSegment = pathname.slice('/admin/inspections/'.length);
    if (rawSegment && rawSegment !== 'new' && !rawSegment.includes('/')) {
      return (
        <ProtectedAdminRoute>
          <AdminInspectionDetail inspectionId={decodeURIComponent(rawSegment)} />
        </ProtectedAdminRoute>
      );
    }
  }

  if (pathname === '/engineer/login') {
    return <EngineerLogin />;
  }

  if (pathname === '/engineer/dashboard' || pathname === '/engineer') {
    return (
      <ProtectedEngineerRoute>
        <EngineerDashboard />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/inspections/new') {
    const params = new URLSearchParams(window.location.search);
    const hasWizardTarget = Boolean(params.get('assignment') || params.get('draft'));
    return (
      <ProtectedEngineerRoute>
        {hasWizardTarget ? <NewInspection /> : <NewInspectionSelection />}
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/inspections/scheduled') {
    return (
      <ProtectedEngineerRoute>
        <MyScheduledInspections />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/inspections/form') {
    return (
      <ProtectedEngineerRoute>
        <NewInspection />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/inspections') {
    return (
      <ProtectedEngineerRoute>
        <MyInspections />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname.startsWith('/engineer/inspections/')) {
    const rawSegment = pathname.slice('/engineer/inspections/'.length);
    if (
      rawSegment &&
      rawSegment !== 'new' &&
      rawSegment !== 'scheduled' &&
      rawSegment !== 'form' &&
      !rawSegment.includes('/')
    ) {
      return (
        <ProtectedEngineerRoute>
          <EngineerInspectionDetail inspectionId={decodeURIComponent(rawSegment)} />
        </ProtectedEngineerRoute>
      );
    }
  }

  if (pathname === '/engineer/assessment') {
    return (
      <ProtectedEngineerRoute>
        <EngineerGisWorkspacePage moduleId="road-assessment" />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/reports') {
    return (
      <ProtectedEngineerRoute>
        <EngineerGisWorkspacePage moduleId="inspection-reports" />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/complaints') {
    return (
      <ProtectedEngineerRoute>
        <EngineerGisWorkspacePage moduleId="citizen-complaints" />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/maintenance') {
    return (
      <ProtectedEngineerRoute>
        <EngineerGisWorkspacePage moduleId="maintenance-tracking" />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/notifications') {
    return (
      <ProtectedEngineerRoute>
        <EngineerNotifications />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/engineer/profile' || pathname === '/engineer/details') {
    return (
      <ProtectedEngineerRoute>
        <EngineerDetails />
      </ProtectedEngineerRoute>
    );
  }

  if (pathname === '/citizen/register') {
    return <CitizenRegister />;
  }

  if (pathname === '/citizen/login') {
    return <CitizenLogin />;
  }

  if (pathname === '/citizen/dashboard' || pathname === '/citizen') {
    return (
      <ProtectedCitizenRoute>
        <CitizenDashboard />
      </ProtectedCitizenRoute>
    );
  }

  if (pathname === '/citizen/complaints/new') {
    return (
      <ProtectedCitizenRoute>
        <CitizenSubmitComplaint />
      </ProtectedCitizenRoute>
    );
  }

  if (pathname.startsWith('/citizen/complaints/')) {
    const rawId = pathname.slice('/citizen/complaints/'.length);
    if (rawId && rawId !== 'new' && !rawId.includes('/')) {
      return (
        <ProtectedCitizenRoute>
          <CitizenComplaintDetail reportId={decodeURIComponent(rawId)} />
        </ProtectedCitizenRoute>
      );
    }
  }

  if (pathname === '/citizen/profile') {
    return (
      <ProtectedCitizenRoute>
        <CitizenProfile />
      </ProtectedCitizenRoute>
    );
  }

  if (pathname === '/citizen/notifications') {
    return (
      <ProtectedCitizenRoute>
        <CitizenNotifications />
      </ProtectedCitizenRoute>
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
    <ThemeProvider>
      <RouterProvider>
        <AuthProvider>
          <EngineerAuthProvider>
            <CitizenAuthProvider>
              <AppRoutes />
            </CitizenAuthProvider>
          </EngineerAuthProvider>
        </AuthProvider>
      </RouterProvider>
    </ThemeProvider>
  );
}

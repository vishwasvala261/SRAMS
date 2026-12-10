import React, { useEffect, useState } from 'react';
import { useEngineerAuth } from '../../../context/EngineerAuthContext.jsx';
import { useRouter } from '../../../router.jsx';
import EngineerSidebar from './EngineerSidebar.jsx';
import EngineerHeader from './EngineerHeader.jsx';
import {
  listEngineerNotifications,
  markEngineerNotificationRead
} from '../../../services/notificationService.js';
import '../../../styles/adminDashboard.css';

export default function EngineerPortalShell({
  activeItemId = 'home',
  title = 'Engineer Operations Overview',
  subtitle,
  onRequestNavigate,
  children
}) {
  const { engineer, logout } = useEngineerAuth();
  const { navigate } = useRouter();

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);
  const [notifications, setNotifications] = useState([]);

  useEffect(() => {
    if (!engineer?.engineer_id) return undefined;
    let active = true;
    listEngineerNotifications()
      .then((res) => {
        if (active && Array.isArray(res?.notifications)) {
          setNotifications(res.notifications);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [engineer?.engineer_id]);

  const safeNavigate = (targetPath) => {
    if (!targetPath) return;
    if (onRequestNavigate) {
      onRequestNavigate(targetPath);
    } else {
      navigate(targetPath);
    }
  };

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 768) {
        setIsMobileSidebarOpen(false);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setIsMobileSidebarOpen(false);
      }
    };

    window.addEventListener('resize', handleResize);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('resize', handleResize);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  if (!engineer) {
    return null;
  }

  const handleNavigateItem = (item) => {
    if (item?.path) {
      safeNavigate(item.path);
    }
  };

  const handleOpenProfile = () => {
    safeNavigate('/engineer/profile');
  };

  const handleOpenNotifications = () => {
    safeNavigate('/engineer/notifications');
  };

  const handleLogout = async () => {
    if (isLoggingOut) return;
    setIsLoggingOut(true);
    try {
      await logout();
      navigate('/engineer/login', { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  };

  return (
    <div className="srams-dashboard-shell" data-testid="engineer-portal-shell">
      <EngineerSidebar
        engineer={engineer}
        activeItemId={activeItemId}
        isCollapsed={isSidebarCollapsed}
        isMobileOpen={isMobileSidebarOpen}
        isLoggingOut={isLoggingOut}
        onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNavigateItem={handleNavigateItem}
        onLogout={handleLogout}
      />

      <div className="srams-dashboard-main-column">
        <EngineerHeader
          title={title}
          subtitle={subtitle}
          engineer={engineer}
          notifications={notifications}
          isLoggingOut={isLoggingOut}
          onOpenMobileMenu={() => setIsMobileSidebarOpen(true)}
          onSelectNotification={(item) => {
            const nid = item?.notification_id || item?.id;
            if (item?.unread && nid) {
              setNotifications((prev) =>
                prev.map((n) => (n.notification_id === nid ? { ...n, unread: false, is_read: true } : n))
              );
              markEngineerNotificationRead(nid).catch(() => {});
            }
            safeNavigate(item?.action_url || '/engineer/notifications');
          }}
          onOpenNotifications={handleOpenNotifications}
          onOpenProfile={handleOpenProfile}
          onLogout={handleLogout}
        />

        <main className="srams-dashboard-content srams-eng-portal-content">
          {children}
        </main>
      </div>
    </div>
  );
}

import React from 'react';
import { AdminUiIcon } from '../../Icons.jsx';

export const DASHBOARD_NAVIGATION_ITEMS = [
  {
    id: 'dashboard',
    label: 'Dashboard',
    icon: 'dashboard',
    path: '/admin/dashboard'
  },
  {
    id: 'national-gis',
    label: 'National GIS',
    icon: 'road',
    path: '/gis'
  },
  {
    id: 'road-management',
    label: 'Road Management',
    icon: 'road'
  },
  {
    id: 'engineer-management',
    label: 'Engineer Management',
    icon: 'engineers',
    path: '/admin/engineers'
  },
  {
    id: 'inspections',
    label: 'Inspections',
    icon: 'clipboard',
    path: '/admin/inspections'
  },
  {
    id: 'maintenance',
    label: 'Maintenance',
    icon: 'maintenance'
  },
  {
    id: 'complaints',
    label: 'Complaints',
    icon: 'complaints'
  },
  {
    id: 'reports-analytics',
    label: 'Reports & Analytics',
    icon: 'analytics'
  }
];

export default function NavigationMenu({
  items = DASHBOARD_NAVIGATION_ITEMS,
  activeItemId = 'dashboard',
  isCollapsed = false,
  onSelectItem
}) {
  return (
    <nav className="srams-sidebar-nav" aria-label="Administration Modules">
      {!isCollapsed && <span className="srams-nav-section-label">Navigation</span>}
      <ul className="srams-nav-list">
        {items.map((item) => {
          const isActive = item.id === activeItemId;
          return (
            <li key={item.id} className="srams-nav-item">
              <button
                type="button"
                className={`srams-nav-button ${isActive ? 'is-active' : ''}`}
                aria-current={isActive ? 'page' : undefined}
                aria-label={isCollapsed ? item.label : undefined}
                title={isCollapsed ? item.label : undefined}
                onClick={() => onSelectItem && onSelectItem(item)}
              >
                <span className="srams-nav-icon">
                  <AdminUiIcon name={item.icon} size={19} />
                </span>
                {!isCollapsed && <span className="srams-nav-label">{item.label}</span>}
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

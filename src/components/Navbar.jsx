import React, { useState } from 'react';
import { SramsLogoIcon } from './Icons.jsx';
import ThemeToggle from './ThemeToggle.jsx';
import { RouteLink, useRouter } from '../router.jsx';

export default function Navbar({ selectedRoleTitle }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useRouter();
  const isHome = pathname === '/';

  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="site-header">
      <div className="top-utility-bar">
        <div className="container utility-inner">
          <span>Smart Road Asset &amp; Maintenance Management System</span>
          <span className="utility-tag">Unified Public &amp; Municipal Infrastructure Portal</span>
        </div>
      </div>

      <nav className="navbar" aria-label="Primary Navigation">
        <div className="container navbar-inner">
          {isHome ? (
            <a href="#home" className="brand-link" onClick={closeMenu}>
              <SramsLogoIcon />
              <div className="brand-text">
                <span className="brand-name">SRAMS</span>
                <span className="brand-subtitle">Road Asset Management</span>
              </div>
            </a>
          ) : (
            <RouteLink to="/" className="brand-link" onClick={closeMenu}>
              <SramsLogoIcon />
              <div className="brand-text">
                <span className="brand-name">SRAMS</span>
                <span className="brand-subtitle">Road Asset Management</span>
              </div>
            </RouteLink>
          )}

          <div className="navbar-right-controls">
            <div className={`nav-menu ${menuOpen ? 'is-open' : ''}`}>
              <ul className="nav-links">
                <li>
                  {isHome ? (
                    <a href="#home" onClick={closeMenu}>Home</a>
                  ) : (
                    <RouteLink to="/" onClick={closeMenu}>Home</RouteLink>
                  )}
                </li>
                <li>
                  {isHome ? (
                    <a href="#about" onClick={closeMenu}>About</a>
                  ) : (
                    <RouteLink to="/#about" onClick={closeMenu}>About</RouteLink>
                  )}
                </li>
                <li>
                  {isHome ? (
                    <a href="#features" onClick={closeMenu}>Features</a>
                  ) : (
                    <RouteLink to="/#features" onClick={closeMenu}>Features</RouteLink>
                  )}
                </li>
                <li>
                  {isHome ? (
                    <a href="#contact" onClick={closeMenu}>Contact</a>
                  ) : (
                    <RouteLink to="/#contact" onClick={closeMenu}>Contact</RouteLink>
                  )}
                </li>
                <li>
                  <RouteLink
                    to="/gis"
                    className={pathname === '/gis' ? 'is-active-link' : ''}
                    onClick={closeMenu}
                  >
                    National GIS
                  </RouteLink>
                </li>
                <li>
                  <RouteLink
                    to="/admin/register"
                    className={pathname === '/admin/register' ? 'is-active-link' : ''}
                    onClick={closeMenu}
                  >
                    Dept. Registration
                  </RouteLink>
                </li>
              </ul>

              {isHome ? (
                <a href="#login-as" className="btn btn-primary nav-login-btn" onClick={closeMenu}>
                  {selectedRoleTitle ? `Role: ${selectedRoleTitle}` : 'Login As'}
                </a>
              ) : (
                <RouteLink
                  to="/#login-as"
                  className="btn btn-primary nav-login-btn"
                  onClick={closeMenu}
                >
                  Login As
                </RouteLink>
              )}
            </div>

            <ThemeToggle variant="navbar" />

            <button
              type="button"
              className="mobile-menu-btn"
              aria-expanded={menuOpen}
              aria-label="Toggle navigation menu"
              onClick={() => setMenuOpen((prev) => !prev)}
            >
              <span className="hamburger-line" />
              <span className="hamburger-line" />
              <span className="hamburger-line" />
            </button>
          </div>
        </div>
      </nav>
    </header>
  );
}

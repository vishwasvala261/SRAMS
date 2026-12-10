import React, { useState } from 'react';
import Navbar from '../components/Navbar.jsx';
import RoleSection from '../components/RoleSection.jsx';
import { FeatureIcon, SramsLogoIcon } from '../components/Icons.jsx';
import { RouteLink } from '../router.jsx';

const CORE_FEATURES = [
  {
    id: 'profiles',
    icon: 'profile',
    title: 'Digital Road Profiles',
    description:
      'Maintain structured records for each road segment, including surface type, carriageway width, ward boundary, and construction specifications.'
  },
  {
    id: 'gis',
    icon: 'gis',
    title: 'GIS-Based Road Mapping',
    description:
      'Visualize municipal road corridors, spatial boundaries, reported defect locations, and active maintenance zones on an interactive map.'
  },
  {
    id: 'ai',
    icon: 'ai',
    title: 'AI Road Damage Detection',
    description:
      'Process inspection photographs using computer vision models to identify potholes, surface cracking, raveling, and pavement edge wear.'
  },
  {
    id: 'rhi',
    icon: 'health',
    title: 'Road Health Index',
    description:
      'Evaluate pavement condition using a standardized scoring index derived from defect severity, distress density, and segment criticality.'
  },
  {
    id: 'recommendations',
    icon: 'maintenance',
    title: 'Maintenance Recommendations',
    description:
      'Support engineering decisions with structured repair suggestions ranging from preventive crack sealing and patching to full resurfacing.'
  },
  {
    id: 'history',
    icon: 'analytics',
    title: 'Repair History and Analytics',
    description:
      'Log completed maintenance works and analyze historical defect trends to identify recurring deterioration across road corridors.'
  },
  {
    id: 'complaints',
    icon: 'citizen',
    title: 'Citizen Complaint Management',
    description:
      'Allow residents to report road hazards with site photographs and location details while tracking complaint verification and repair progress.'
  }
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Road Registration',
    detail: 'Catalog road segments with spatial coordinates, dimensions, and surface metadata.'
  },
  {
    step: '02',
    title: 'Inspection',
    detail: 'Collect field observations, citizen submissions, and surface imagery along corridors.'
  },
  {
    step: '03',
    title: 'AI Detection',
    detail: 'Classify and localize pavement distress patterns from uploaded road photographs.'
  },
  {
    step: '04',
    title: 'Road Health Assessment',
    detail: 'Compute the segment Road Health Index to rank urgency objectively.'
  },
  {
    step: '05',
    title: 'Maintenance Planning',
    detail: 'Assign recommended interventions, prioritize repairs, and update asset history.'
  }
];

export default function HomePage() {
  const [selectedRole, setSelectedRole] = useState(null);

  return (
    <div className="app-shell">
      <Navbar selectedRoleTitle={selectedRole?.shortLabel || null} />

      <main>
        {/* 2. Hero Section */}
        <section id="home" className="hero-section">
          <div className="container">
            <div className="row g-4 g-lg-5 align-items-center">
              <div className="col-12 col-lg-6">
                <div className="hero-content">
                  <div className="hero-badge">
                    <span className="badge-dot" />
                    <span>Municipal Road Infrastructure Platform</span>
                  </div>

                  <h1 className="hero-title">Building Smarter Roads for Smarter Cities.</h1>

                  <p className="hero-subtitle">
                    An intelligent road infrastructure management platform combining AI-powered road
                    damage detection, GIS mapping and data-driven maintenance planning.
                  </p>

                  <div className="hero-actions d-flex flex-column flex-sm-row gap-2 gap-sm-3">
                    <a href="#login-as" className="btn btn-primary btn-lg">
                      Choose User Role
                    </a>
                    <a href="#features" className="btn btn-outline btn-lg">
                      Explore Platform
                    </a>
                  </div>

                  <div
                    className="hero-highlights row g-3 pt-3 mt-1"
                    aria-label="Core Platform Capabilities"
                  >
                    <div className="col-12 col-sm-4">
                      <div className="highlight-item">
                        <strong>Standardized Inventory</strong>
                        <span>Digital segment &amp; GIS records</span>
                      </div>
                    </div>
                    <div className="col-12 col-sm-4">
                      <div className="highlight-item highlight-bordered">
                        <strong>Automated Inspection</strong>
                        <span>Vision-based distress analysis</span>
                      </div>
                    </div>
                    <div className="col-12 col-sm-4">
                      <div className="highlight-item highlight-bordered">
                        <strong>Shared Accountability</strong>
                        <span>Admin, engineer &amp; citizen portal</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="col-12 col-lg-6">
                <div className="hero-media">
                  <figure className="hero-figure mb-0">
                    <img
                      src="/hero-road.jpg"
                      alt="Modern multi-lane municipal road corridor and overpass infrastructure"
                      className="hero-image img-fluid"
                    />
                    <figcaption className="hero-caption">
                      <span className="caption-label">INFRASTRUCTURE CORRIDOR VIEW</span>
                      <span className="caption-text">
                        Structured asset documentation, condition monitoring, and preventive
                        lifecycle upkeep
                      </span>
                    </figcaption>
                  </figure>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 3. Platform Introduction */}
        <section id="about" className="section intro-section">
          <div className="container">
            <div className="row g-4 g-lg-5 align-items-start">
              <div className="col-12 col-lg-6">
                <div className="intro-lead">
                  <span className="section-eyebrow">About SRAMS</span>
                  <h2 className="section-title">
                    Transitioning from Reactive Patching to Planned Road Maintenance
                  </h2>
                  <p className="intro-paragraph">
                    Urban road networks often suffer from fragmented record-keeping, manual
                    paper-based surveys, and disconnected public grievance channels. Without a
                    unified view of pavement condition and past repairs, maintenance teams are
                    forced to respond after severe damage has already disrupted commuters.
                  </p>
                  <p className="intro-paragraph mb-0">
                    <strong>SRAMS (Smart Road Asset &amp; Maintenance Management System)</strong>{' '}
                    addresses this gap by bringing road inventories, spatial mapping, image-assisted
                    defect detection, and citizen reporting into a single structured platform—helping
                    civic bodies prioritize repairs transparently and extend pavement service life.
                  </p>
                </div>
              </div>

              <div className="col-12 col-lg-6">
                <div className="intro-pillars d-flex flex-column gap-3">
                  <div className="pillar-card">
                    <span className="pillar-tag">01 / PROBLEM ADDRESSED</span>
                    <h3>Fragmented Infrastructure Data</h3>
                    <p>
                      Replaces scattered spreadsheets and isolated complaint logs with a continuous,
                      segment-level digital record for every municipal road.
                    </p>
                  </div>

                  <div className="pillar-card">
                    <span className="pillar-tag">02 / TECHNICAL APPROACH</span>
                    <h3>Objective Condition Scoring</h3>
                    <p>
                      Combines field inspections and AI damage detection to compute consistent Road
                      Health Index ratings rather than relying solely on subjective visual
                      estimates.
                    </p>
                  </div>

                  <div className="pillar-card">
                    <span className="pillar-tag">03 / PUBLIC COORDINATION</span>
                    <h3>Connected Stakeholder Workflow</h3>
                    <p>
                      Links administrators, municipal civil engineers, and citizens through one
                      common portal for clear visibility from hazard reporting to maintenance
                      execution.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 4. Core Features */}
        <section id="features" className="section features-section">
          <div className="container">
            <div className="section-header">
              <span className="section-eyebrow">System Capabilities</span>
              <h2 className="section-title">Core Platform Features</h2>
              <p className="section-description">
                Designed around practical civil engineering and municipal asset management workflows,
                from baseline road cataloging to post-repair tracking.
              </p>
            </div>

            <div className="row row-cols-1 row-cols-sm-2 row-cols-lg-3 row-cols-xl-4 g-3 g-md-4">
              {CORE_FEATURES.map((feature) => (
                <div key={feature.id} className="col d-flex">
                  <article className="feature-card w-100 h-100">
                    <div className="feature-icon-wrap">
                      <FeatureIcon type={feature.icon} />
                    </div>
                    <h3 className="feature-title">{feature.title}</h3>
                    <p className="feature-description">{feature.description}</p>
                  </article>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 5. How SRAMS Works */}
        <section id="workflow" className="section workflow-section">
          <div className="container">
            <div className="section-header">
              <span className="section-eyebrow">Operational Lifecycle</span>
              <h2 className="section-title">How SRAMS Works</h2>
              <p className="section-description">
                A structured five-stage engineering workflow connecting field data capture directly to
                actionable road maintenance planning.
              </p>
            </div>

            <ol className="row row-cols-1 row-cols-sm-2 row-cols-lg-5 g-3 list-unstyled mb-0">
              {WORKFLOW_STEPS.map((item, index) => (
                <li key={item.step} className="col d-flex">
                  <div className="workflow-step w-100 h-100">
                    <div className="workflow-step-header">
                      <span className="workflow-number">{item.step}</span>
                      {index < WORKFLOW_STEPS.length - 1 && (
                        <span className="workflow-arrow d-none d-lg-inline" aria-hidden="true">
                          &rarr;
                        </span>
                      )}
                    </div>
                    <h3 className="workflow-title">{item.title}</h3>
                    <p className="workflow-detail">{item.detail}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* 6. Login As Section */}
        <RoleSection
          selectedRole={selectedRole?.id || null}
          onSelectRole={(role) => setSelectedRole(role)}
        />
      </main>

      {/* 7. Footer */}
      <footer id="contact" className="site-footer">
        <div className="container">
          <div className="row g-4 pb-4">
            <div className="col-12 col-lg-5">
              <div className="footer-brand">
                <SramsLogoIcon />
                <div>
                  <span className="footer-brand-name">SRAMS</span>
                  <span className="footer-brand-sub">
                    Smart Road Asset &amp; Maintenance Management System
                  </span>
                </div>
              </div>
              <p className="footer-description">
                A unified civil infrastructure platform integrating digital road inventories, GIS
                corridor mapping, AI-assisted surface damage detection, and structured maintenance
                planning.
              </p>
            </div>

            <div className="col-12 col-sm-6 col-lg-3">
              <h3 className="footer-heading">Platform Navigation</h3>
              <ul className="footer-links">
                <li><a href="#home">Home</a></li>
                <li><a href="#about">About SRAMS</a></li>
                <li><a href="#features">Core Features</a></li>
                <li><a href="#workflow">How SRAMS Works</a></li>
                <li><a href="#login-as">Login As Portal</a></li>
                <li><RouteLink to="/gis">National GIS Map</RouteLink></li>
                <li><RouteLink to="/admin/register">Department Registration</RouteLink></li>
              </ul>
            </div>

            <div className="col-12 col-sm-6 col-lg-4">
              <h3 className="footer-heading">Contact &amp; Project Credits</h3>
              <ul className="footer-meta-list">
                <li>
                  <strong>Project Category:</strong> Second-Year Engineering Major Project
                </li>
                <li>
                  <strong>Focus Domain:</strong> Smart Civic Infrastructure, GIS &amp; Computer Vision
                </li>
                <li>
                  <strong>Project Inquiry:</strong> srams.project@engineering.edu
                </li>
              </ul>
            </div>
          </div>
        </div>

        <div className="footer-bottom">
          <div className="container d-flex flex-column flex-sm-row justify-content-between align-items-sm-center gap-2">
            <span>
              &copy; {new Date().getFullYear()} SRAMS Project Team. Built for Academic &amp; Civic
              Infrastructure Research.
            </span>
            <span>Version 1.0 &mdash; Public Entry Portal</span>
          </div>
        </div>
      </footer>
    </div>
  );
}

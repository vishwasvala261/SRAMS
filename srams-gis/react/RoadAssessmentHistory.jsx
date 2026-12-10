import React from 'react';

export default function RoadAssessmentHistory({ assessments = [] }) {
  if (!assessments.length) {
    return (
      <div className="gis-subpanel">
        <h4>Assessment History</h4>
        <p className="gis-muted-note">No verified assessments recorded yet. Segment remains unverified (GREY).</p>
      </div>
    );
  }

  return (
    <div className="gis-subpanel">
      <h4>Assessment History ({assessments.length})</h4>
      <ul className="gis-history-list">
        {assessments.map((a) => (
          <li key={a.assessment_id} className="gis-history-item">
            <div className="hit-top">
              <span className={`cond-badge cond-${a.condition}`}>{a.condition.toUpperCase()}</span>
              <span>Priority: {a.maintenance_priority}</span>
            </div>
            <div className="hit-meta">
              <span>Evidence: {a.evidence_count}</span>
              <span>Unique Issues: {a.unique_damage_count}</span>
              <span>{new Date(a.assessed_at).toLocaleDateString()}</span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

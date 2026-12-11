/**
 * Centralized SRAMS road maintenance priority, urgency, and color classification.
 * Shared across Priority and Urgency Summary cards and Repair Priority table badges.
 */

export const PRIORITY_CLASSIFICATIONS = Object.freeze([
  Object.freeze({
    key: 'immediate',
    priority: 'Immediate',
    urgency: 'Emergency',
    tone: 'red',
    backgroundColor: '#FCE4E4',
    foregroundColor: '#B42318',
    borderColor: '#F3C3C3',
    darkBackgroundColor: 'rgba(227, 107, 107, 0.18)',
    darkForegroundColor: '#F28B8B',
    darkBorderColor: 'rgba(227, 107, 107, 0.45)'
  }),
  Object.freeze({
    key: 'high',
    priority: 'High',
    urgency: 'Urgent',
    tone: 'orange',
    backgroundColor: '#FCE8D5',
    foregroundColor: '#C65A0A',
    borderColor: '#F2CCA8',
    darkBackgroundColor: 'rgba(232, 138, 74, 0.18)',
    darkForegroundColor: '#F5AD6B',
    darkBorderColor: 'rgba(232, 138, 74, 0.45)'
  }),
  Object.freeze({
    key: 'moderate',
    priority: 'Moderate',
    urgency: 'No urgency',
    tone: 'yellow',
    backgroundColor: '#FFF3C4',
    foregroundColor: '#946B00',
    borderColor: '#EDE09D',
    darkBackgroundColor: 'rgba(232, 173, 74, 0.18)',
    darkForegroundColor: '#E8AD4A',
    darkBorderColor: 'rgba(232, 173, 74, 0.45)'
  }),
  Object.freeze({
    key: 'low',
    priority: 'Low',
    urgency: 'Routine',
    tone: 'blue',
    backgroundColor: '#DCEBFA',
    foregroundColor: '#185A9D',
    borderColor: '#BBD5F0',
    darkBackgroundColor: 'rgba(46, 155, 181, 0.2)',
    darkForegroundColor: '#79CBE0',
    darkBorderColor: 'rgba(46, 155, 181, 0.45)'
  })
]);

const PRIORITY_LOOKUP = new Map();
PRIORITY_CLASSIFICATIONS.forEach((entry) => {
  PRIORITY_LOOKUP.set(entry.key, entry);
  PRIORITY_LOOKUP.set(entry.priority.toLowerCase(), entry);
});

export function resolvePriorityClassification(value) {
  if (typeof value !== 'string') {
    return null;
  }
  const normalized = value.trim().toLowerCase();
  return PRIORITY_LOOKUP.get(normalized) || null;
}

const DASHBOARD_PRIORITY_MAP = Object.freeze({
  critical: 'immediate',
  immediate: 'immediate',
  high: 'high',
  medium: 'moderate',
  moderate: 'moderate',
  low: 'low'
});

export function normalizeDashboardPriority(value) {
  const normalized = String(value ?? '').trim().toLowerCase();
  if (!normalized || normalized === 'unassessed') return 'Unassessed';
  return DASHBOARD_PRIORITY_MAP[normalized] || normalized;
}

export function getPriorityCssVariables(classification) {
  if (!classification) {
    return undefined;
  }
  return {
    '--priority-bg-light': classification.backgroundColor,
    '--priority-fg-light': classification.foregroundColor,
    '--priority-border-light': classification.borderColor,
    '--priority-bg-dark': classification.darkBackgroundColor,
    '--priority-fg-dark': classification.darkForegroundColor,
    '--priority-border-dark': classification.darkBorderColor
  };
}

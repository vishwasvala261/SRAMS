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
    borderColor: '#F3C3C3'
  }),
  Object.freeze({
    key: 'high',
    priority: 'High',
    urgency: 'Urgent',
    tone: 'orange',
    backgroundColor: '#FCE8D5',
    foregroundColor: '#C65A0A',
    borderColor: '#F2CCA8'
  }),
  Object.freeze({
    key: 'moderate',
    priority: 'Moderate',
    urgency: 'No urgency',
    tone: 'yellow',
    backgroundColor: '#FFF3C4',
    foregroundColor: '#946B00',
    borderColor: '#EDE09D'
  }),
  Object.freeze({
    key: 'low',
    priority: 'Low',
    urgency: 'Routine',
    tone: 'blue',
    backgroundColor: '#DCEBFA',
    foregroundColor: '#185A9D',
    borderColor: '#BBD5F0'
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

export function getPriorityCssVariables(classification) {
  if (!classification) {
    return undefined;
  }
  return {
    '--priority-bg': classification.backgroundColor,
    '--priority-fg': classification.foregroundColor,
    '--priority-border': classification.borderColor
  };
}

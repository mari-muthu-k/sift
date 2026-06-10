import type { Alert, AlertDetail, Decision, Disposition, DriftSignal, FixProposal, TypologySummary, LessonProposal, LessonEntry } from '../interfaces/types';
import { req } from './base';
export { ApiError } from './base';

export function getAlerts(params?: { status?: string; typology?: string }): Promise<Alert[]> {
  const qs = new URLSearchParams();
  if (params?.status) qs.set('status', params.status);
  if (params?.typology) qs.set('typology', params.typology);
  const q = qs.toString();
  return req(`/alerts${q ? `?${q}` : ''}`);
}

export function getAlert(alertId: string): Promise<AlertDetail> {
  return req(`/alerts/${alertId}`);
}

export function getDecisions(): Promise<Decision[]> {
  return req('/decisions');
}

export function getDecision(alertId: string): Promise<Decision> {
  return req(`/decisions/${alertId}`);
}

export function getDispositionsList(): Promise<Disposition[]> {
  return req('/dispositions/list');
}

export function postDecision(alertId: string): Promise<Decision> {
  return req(`/decisions/${alertId}`, { method: 'POST' });
}

export function postAnnotation(alertId: string, reasoningQuality: string): Promise<{ annotated: boolean }> {
  return req(`/decisions/${alertId}/annotate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ reasoning_quality: reasoningQuality }),
  });
}

export function postDisposition(alertId: string, outcome: string, rationale?: string): Promise<Disposition> {
  return req(`/dispositions/${alertId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ outcome, ...(rationale ? { rationale } : {}) }),
  });
}

export function getDriftSignals(): Promise<DriftSignal[]> {
  return req('/healing/drift');
}

export function getProposals(): Promise<FixProposal[]> {
  return req('/healing/proposals');
}

export function adoptProposal(proposalId: string): Promise<FixProposal> {
  return req(`/healing/proposals/${proposalId}/adopt`, { method: 'POST' });
}

export function rejectProposal(proposalId: string): Promise<FixProposal> {
  return req(`/healing/proposals/${proposalId}/reject`, { method: 'POST' });
}

export function getTypologySummaries(): Promise<TypologySummary[]> {
  return req('/healing/typologies');
}

export function triggerConsolidate(): Promise<{ status: string; proposals_created: number; typologies_skipped: string[] }> {
  return req('/healing/consolidate', { method: 'POST' });
}

export function getLessonProposals(typology: string): Promise<LessonProposal[]> {
  return req(`/healing/proposals?typology=${encodeURIComponent(typology)}`);
}

export function getLessonEntries(typology: string): Promise<LessonEntry[]> {
  return req(`/healing/lessons?typology=${encodeURIComponent(typology)}`);
}

export function approveLessonProposal(
  typology: string,
  proposalId: string,
): Promise<{ version: number; applied_ts: string }> {
  return req('/healing/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ typology, proposal_id: proposalId }),
  });
}

export function rejectLessonProposal(
  typology: string,
  proposalId: string,
): Promise<{ ok: boolean }> {
  return req('/healing/reject', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ typology, proposal_id: proposalId }),
  });
}

import type { ConsistencyStatus, ConsultationFlag, TrustBand, VerificationStatus } from '../types/api';

export const trustBandLabel: Record<TrustBand, string> = {
  high: '신뢰도 높음',
  medium: '신뢰도 보통',
  low: '신뢰도 낮음',
  unverified: '검증 불가',
};

export const flagLabel: Record<ConsultationFlag, string> = {
  insufficient_evidence: '근거가 부족한 답변이 포함되어 있어요',
  uncited_claim_detected: '인용되지 않은 주장이 감지됐어요',
  gate_partial_failure: '일부 검증 절차가 완료되지 않았어요',
};

export const verificationLabel: Record<VerificationStatus, string> = {
  verified_exists: '확인됨',
  not_found: '확인되지 않음',
  unverifiable: '확인 불가 (수집 범위 밖)',
};

export const consistencyLabel: Record<ConsistencyStatus, string> = {
  entailment: '일치함',
  neutral: '관련 있으나 직접 뒷받침 안 함',
  contradiction: '모순 발견',
  not_checked: '아직 검증 전',
};

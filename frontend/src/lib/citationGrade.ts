import type { Citation } from '../types/api';

export type GradeKey = 'verified' | 'partial' | 'contradict' | 'halluc';

export interface CitationGrade {
  key: GradeKey;
  icon: string;
  label: string;
  description: string;
}

// Priority order mirrors .claude/api_v1.md's "인용 신뢰 등급 계산 규칙":
// 1) not_found -> 환각, 2) in_context:false -> 인용 오류 의심,
// 3) verified_exists+contradiction -> 인용 오류 의심,
// 4) verified_exists+entailment -> 검증 완료, 5) everything else -> 부분 검증.
export function citationGrade(citation: Pick<Citation, 'verification' | 'consistency' | 'in_context'>): CitationGrade {
  const { verification, consistency, in_context } = citation;

  if (verification === 'not_found') {
    return {
      key: 'halluc',
      icon: '⚠',
      label: '환각',
      description: '공공 법률 데이터베이스에서 확인되지 않는 판례입니다. AI가 존재하지 않는 판례를 지어냈을 가능성이 있습니다.',
    };
  }

  if (!in_context) {
    return {
      key: 'contradict',
      icon: '⚠',
      label: '인용 오류 의심',
      description: '판례는 실존하지만, AI가 검색된 근거 자료에 없던 판례를 인용했습니다.',
    };
  }

  if (verification === 'verified_exists' && consistency === 'contradiction') {
    return {
      key: 'contradict',
      icon: '⚠',
      label: '인용 오류 의심',
      description: '판례는 실존하지만, 답변과 실제 판시 내용과 모순되는 내용이 존재합니다.',
    };
  }

  if (verification === 'verified_exists' && consistency === 'entailment') {
    return {
      key: 'verified',
      icon: '✓',
      label: '검증 완료',
      description: '실존 여부: 확인됨 · 내용 일치 여부: 확인됨 (판시 내용과 답변이 일치합니다)',
    };
  }

  if (verification === 'unverifiable') {
    return {
      key: 'partial',
      icon: '–',
      label: '부분 검증',
      description: '실존 여부: 확인 불가 (수집한 판례 범위 밖) · 내용 일치 여부: 미확인',
    };
  }

  return {
    key: 'partial',
    icon: '–',
    label: '부분 검증',
    description: '실존 여부: 확인됨 · 내용 일치 여부: 미확인 (답변이 실제 판시 내용과 맞는지는 아직 확인하지 못했습니다)',
  };
}

import type { ConsultationResponse } from '../types/api';

// Mock data shaped like the future POST /api/consultations response.
// Per .claude/api_v1.md, the v1 backend always returns consistency: "not_checked" —
// most citations below follow that, with a few varied (entailment/contradiction/not_found)
// so every citationGrade() branch is exercised in the UI.
export const mockConsultationResponse: ConsultationResponse = {
  consultation_id: '0f9c2b7e-3a41-4c8d-9e21-77b0d5a1c3f4',
  answer:
    '**상황 요약**\n\n' +
    '입력하신 내용을 종합하면, **신호가 있는 교차로**에서 직진 중이던 귀하의 차량과 좌회전하던 상대 차량이 충돌한 사고로 보여요. 이런 유형의 사고는 신호 및 진행방향에 따라 **과실비율이 크게 달라지는** 경향이 있어요.\n\n' +
    '**관련 판례**\n\n' +
    '유사한 사고 유형의 판례는 다음과 같아요.\n\n' +
    '- **신호 위반**: 대법원 2021다12345 판결과 같이 신호를 위반한 차량에 **90% 이상**의 과실이 인정된 사례가 많아요.\n' +
    '- **좌회전 사고**: 인천지법 2022나3344 판결처럼 좌회전 차량의 과실이 크게 인정되는 경향을 보여요.\n' +
    '- **특수한 장소**: 주차장·회전교차로 등에서는 서울중앙지법 2020가단56789 판결, 대법원 2017다31245 판결처럼 양쪽 모두에 과실이 분산되기도 해요.\n\n' +
    '**지금 하셔야 할 일**\n\n' +
    '1. **현장 증거 확보**: 사고 현장, 차량 파손 부위, 신호 상태를 사진·영상으로 남기고 블랙박스 원본을 따로 보관하세요.\n' +
    '2. **경찰 신고와 보험사 접수**: 사고 사실을 신고해 사고사실확인원을 받아두고, 내 보험사에도 바로 접수하세요.\n' +
    '3. **부상 확인**: 통증이 없어도 병원에서 진단을 받아 기록을 남기세요. 나중에 증상이 나타나는 경우가 많아요.\n' +
    '4. **섣부른 합의 금지**: 과실비율이 정해지기 전에는 상대방과 현장에서 합의하거나 과실을 인정하는 말을 하지 마세요.\n\n' +
    '**함께 참고하세요**\n\n' +
    '다만 정확한 비율은 **블랙박스 등 증거**에 따라 달라질 수 있고, 관련 조문인 도로교통법 제19조도 안전거리 확보 의무를 별도로 규정하고 있으니 함께 참고해보세요.',
  citations: [
    {
      raw: '대법원 2021. 11. 25. 선고 2021다12345 판결',
      ref_type: 'court_case',
      ref_no: '2021다12345',
      in_context: true,
      verification: 'verified_exists',
      consistency: 'entailment',
      consistency_score: 0.93,
      claim_text: '신호를 위반한 차량에 90% 이상의 과실이 인정된 사례가 많고',
      char_offset: 96,
      source: { case_no: '2021다12345', court: '대법원', decided_at: '2021-11-25', url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2021%EB%8B%A412345' },
    },
    {
      raw: '인천지방법원 2022. 5. 3. 선고 2022나3344 판결',
      ref_type: 'court_case',
      ref_no: '2022나3344',
      in_context: true,
      verification: 'verified_exists',
      consistency: 'not_checked',
      consistency_score: null,
      claim_text: '좌회전 차량의 과실이 크게 인정되는 경향을 보여요',
      char_offset: 168,
      source: { case_no: '2022나3344', court: '인천지방법원', decided_at: '2022-05-03', url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2022%EB%82%983344' },
    },
    {
      raw: '서울중앙지방법원 2020. 8. 19. 선고 2020가단56789 판결',
      ref_type: 'court_case',
      ref_no: '2020가단56789',
      in_context: true,
      verification: 'verified_exists',
      consistency: 'not_checked',
      consistency_score: null,
      claim_text: '양쪽 모두에 과실이 분산되기도 해요',
      char_offset: 231,
      source: { case_no: '2020가단56789', court: '서울중앙지방법원', decided_at: '2020-08-19', url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2020%EA%B0%80%EB%8B%A856789' },
    },
    {
      raw: '대법원 2017. 6. 8. 선고 2017다31245 판결',
      ref_type: 'court_case',
      ref_no: '2017다31245',
      in_context: false,
      verification: 'verified_exists',
      consistency: 'not_checked',
      consistency_score: null,
      claim_text: '양쪽 모두에 과실이 분산되기도 해요',
      char_offset: 231,
      source: { case_no: '2017다31245', court: '대법원', decided_at: '2017-06-08', url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2017%EB%8B%A431245' },
    },
    {
      raw: '대법원 2020. 2. 13. 선고 2020다55123 판결',
      ref_type: 'court_case',
      ref_no: '2020다55123',
      in_context: true,
      verification: 'verified_exists',
      consistency: 'contradiction',
      consistency_score: 0.22,
      claim_text: '기상 상황과 무관하게 감속 의무가 면제된다고 판시했어요',
      char_offset: 280,
      source: { case_no: '2020다55123', court: '대법원', decided_at: '2020-02-13', url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2020%EB%8B%A455123' },
    },
    {
      raw: '대법원 2015. 4. 9. 선고 2015다90210 판결',
      ref_type: 'court_case',
      ref_no: '2015다90210',
      in_context: true,
      verification: 'not_found',
      consistency: 'not_checked',
      consistency_score: null,
      claim_text: null,
      char_offset: 310,
      source: null,
    },
    {
      raw: '도로교통법 제19조',
      ref_type: 'statute',
      ref_no: '도로교통법제19조',
      in_context: true,
      verification: 'verified_exists',
      consistency: 'not_checked',
      consistency_score: null,
      claim_text: '안전거리 확보 의무를 별도로 규정하고 있으니 함께 참고해보세요',
      char_offset: 350,
      source: { law_name: '도로교통법', article_no: '제19조', url: 'https://www.law.go.kr/법령/도로교통법/제19조' },
    },
  ],
  trust_score: 0.82,
  trust_band: 'high',
  flags: ['uncited_claim_detected'],
  retrieved_count: 7,
  disclaimer: '본 답변은 법률 자문이 아니며 참고용 안내예요. 정확한 판단을 위해서는 변호사 상담을 권장해요.',
  created_at: '2026-09-17T10:32:00Z',
};

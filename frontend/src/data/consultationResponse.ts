import type { ConsultationResponse } from '../types/api';

// Mock data shaped like the future POST /api/consultations response.
// Per .claude/api_v1.md, the v1 backend always returns consistency: "not_checked" —
// most citations below follow that, with a few varied (entailment/contradiction/not_found)
// so every citationGrade() branch is exercised in the UI.
export const mockConsultationResponse: ConsultationResponse = {
  consultation_id: '0f9c2b7e-3a41-4c8d-9e21-77b0d5a1c3f4',
  answer:
    // 답변 구성: 당신의 경우 → 판례와 법령을 종합하면 → 근거(판례·법령) → 확인해 볼 점
    // 사용자의 상황에 해당하는 표현은 **굵게**, 판례·법령은 종합과 근거 부분에서 다룬다.
    '**당신의 경우**\n' +
    '말씀하신 상황은 **신호가 있는 교차로에서 직진하던 내 차량이 좌회전하던 상대 차량과 충돌한 사고**예요. 신호와 진행 방향에 따라 **과실비율이 크게 달라질 수 있고**, 내 쪽 신호가 정상이었다면 **상대 차량의 책임이 더 무겁게 평가되는 경우가 많아요.**\n\n' +
    '**판례와 법령을 종합하면**\n' +
    '- **신호를 위반한 쪽**에 90% 이상의 과실이 인정되는 경향이 있어요. 신호 위반 여부가 가장 큰 변수예요.\n' +
    '- **좌회전 차량**은 직진 차량의 진행을 방해하지 않을 의무가 있어, 방해했다면 과실이 크게 인정돼요.\n' +
    '- 다만 **내 차량도 안전거리 확보 의무**(도로교통법 제19조)를 지켰는지에 따라 일부 과실이 더해질 수 있어요.\n' +
    '- 주차장·회전교차로 같은 장소에서는 **양쪽에 과실이 나뉘기도** 해요.\n\n' +
    '**근거 판례와 법령**\n' +
    '- 신호 위반 차량의 과실이 크게 인정된 사례: 대법원 2021다12345 판결\n' +
    '- 좌회전 차량의 과실이 크게 인정된 사례: 인천지법 2022나3344 판결\n' +
    '- 양쪽에 과실이 나뉜 사례: 서울중앙지법 2020가단56789 판결, 대법원 2017다31245 판결\n' +
    '- 안전거리 확보 의무: 도로교통법 제19조\n\n' +
    '**확인해 볼 점**\n' +
    '- 사고 현장, 차량 파손 부위, 신호 상태를 사진·영상으로 남기고 **블랙박스 원본**을 따로 보관하세요.\n' +
    '- **상대 차량의 진행 방향과 신호 변경 시점**을 기억나는 대로 적어두세요.\n' +
    '- 정확한 비율은 **블랙박스 등 증거**에 따라 달라질 수 있으니, 보험사나 전문가 상담도 함께 고려해 보세요.',
  citations: [
    {
      raw: '대법원 2021. 11. 25. 선고 2021다12345 판결',
      ref_type: 'court_case',
      ref_no: '2021다12345',
      in_context: true,
      verification: 'verified_exists',
      consistency: 'entailment',
      consistency_score: 0.93,
      claim_text: '신호를 위반한 쪽에 90% 이상의 과실이 인정되는 경향이 있어요',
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
      claim_text: '좌회전 차량은 직진 차량의 진행을 방해하지 않을 의무가 있어, 방해했다면 과실이 크게 인정돼요',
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
      claim_text: '주차장·회전교차로 같은 장소에서는 양쪽에 과실이 나뉘기도 해요',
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
      claim_text: '주차장·회전교차로 같은 장소에서는 양쪽에 과실이 나뉘기도 해요',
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
      claim_text: '내 차량도 안전거리 확보 의무를 지켰는지에 따라 일부 과실이 더해질 수 있어요',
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

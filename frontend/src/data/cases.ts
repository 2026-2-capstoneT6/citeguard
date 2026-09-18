import type { CaseDetail } from '../types/api';

// Mock data shaped exactly like the future GET /api/cases/{case_no} response
// (see .claude/api_v1.md). Content adapted from .claude/traffic-accident-legal-mockup.html.
export const cases: CaseDetail[] = [
  {
    case_no: '2021다12345',
    court: '대법원',
    decided_at: '2021-11-25',
    case_type: '민사',
    instance: '3심',
    title: '교차로 신호위반 추돌사고 손해배상 청구',
    holding:
      '신호가 있는 교차로에서 적색 신호에 진입한 차량은 그 자체로 중대한 주의의무 위반이며, 정상 진행 중이던 상대 차량과의 사고에 대해 압도적인 과실 책임을 진다.',
    summary:
      '신호위반 차량의 일방 과실을 인정, 피해자 보험금 전액에 가까운 배상을 인정한 사례. 신호가 있는 교차로에서 A차량이 적색 신호에 진입해 정상 진행 중이던 B차량과 충돌한 사건으로, 법원은 신호위반이 사고의 직접적 원인이라고 보고 A차량에 90% 이상의 과실을 인정했다.',
    referenced: '도로교통법 제5조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2021%EB%8B%A412345',
  },
  {
    case_no: '2020가단56789',
    court: '서울중앙지방법원',
    decided_at: '2020-08-19',
    case_type: '민사',
    instance: '1심',
    title: '차선변경 중 측면충돌 과실비율 분쟁',
    holding:
      '진로를 변경하는 차량은 도로교통법상 안전 확인 의무를 지며, 이를 위반해 사고를 낸 경우 주된 과실 책임을 진다. 다만 후행 차량의 전방주시·속도 조절 의무도 별개로 평가된다.',
    summary:
      '직진 중이던 차량 옆으로 다른 차량이 차선을 변경하며 접촉한 사고. 차선변경 차량의 진로변경 방법 위반이 주된 원인이나, 후행 차량의 속도 및 주시 의무 위반도 일부 인정되어 60:40 비율로 손해가 분담되었다.',
    referenced: '도로교통법 제19조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2020%EA%B0%80%EB%8B%A856789',
  },
  {
    case_no: '2019다98765',
    court: '대법원',
    decided_at: '2019-12-12',
    case_type: '민사',
    instance: '3심',
    title: '주차장 내 후진 접촉사고',
    holding:
      '주차장 통로는 도로교통법상 도로에 준하는 주의의무가 요구되는 장소이며, 후진하는 차량과 통행하는 차량 모두 서행 및 후방 주시 의무를 진다.',
    summary:
      '주차장 통로에서 한 차량이 후진하던 중 다른 차량과 접촉한 사고. 양 차량 모두 서행 및 후방 주시 의무를 다하지 않았다고 판단되어 과실비율이 50:50으로 산정되었다.',
    referenced: '도로교통법 제27조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2019%EB%8B%A498765',
  },
  {
    case_no: '2022나3344',
    court: '인천지방법원',
    decided_at: '2022-05-03',
    case_type: '민사',
    instance: '2심',
    title: '비보호 좌회전 중 직진차량 충돌',
    holding:
      '비보호 좌회전 구간에서 좌회전하는 차량은 직진 차량의 진행을 방해하지 않을 의무를 지며, 이를 위반해 발생한 사고에 대해서는 큰 과실 책임을 진다.',
    summary:
      '비보호 좌회전 구간에서 좌회전하던 차량이 직진하던 차량과 충돌한 사고. 좌회전 차량에 80%의 과실이 인정되었다.',
    referenced: '도로교통법 제25조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2022%EB%82%983344',
  },
  {
    case_no: '2018다22110',
    court: '대법원',
    decided_at: '2018-09-27',
    case_type: '민사',
    instance: '3심',
    title: '고속도로 급차선변경 후행 추돌',
    holding:
      '고속도로에서 안전거리를 확보하지 않고 급하게 차선을 변경하는 행위는 사고의 주된 원인으로 평가되며, 후행 차량의 안전거리 미확보는 부수적으로 참작된다.',
    summary:
      '고속도로에서 급하게 차선을 변경한 차량을 뒤따르던 차량이 미처 피하지 못하고 추돌한 사고. 차선변경 차량에 85%의 과실이 인정되었다.',
    referenced: '도로교통법 제19조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2018%EB%8B%A422110',
  },
  {
    case_no: '2021가단7788',
    court: '부산지방법원',
    decided_at: '2021-04-14',
    case_type: '민사',
    instance: '1심',
    title: '어린이보호구역 내 서행의무 위반',
    holding:
      '어린이보호구역 내에서 제한속도를 초과해 주행하는 행위는 중대한 과실로 평가되어야 하며, 통상적인 과실비율 산정 기준보다 가중된 책임이 인정될 수 있다.',
    summary:
      '어린이보호구역에서 제한속도를 초과해 주행하던 차량이 골목에서 나오던 차량과 충돌한 사고. 과속 차량에 85%의 과실이 인정되었다.',
    referenced: '도로교통법 제12조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2021%EA%B0%80%EB%8B%A87788',
  },
  {
    case_no: '2020다55123',
    court: '대법원',
    decided_at: '2020-02-13',
    case_type: '민사',
    instance: '3심',
    title: '눈길 미끄러짐 사고 손해배상',
    holding:
      '기상 상황에 맞게 감속하지 않은 채 주행하다 발생한 사고는 운전자의 주의의무 위반으로 평가되나, 선행 차량의 급정거 여부 등 제반 사정이 함께 고려되어야 한다.',
    summary:
      '눈이 내리는 도로에서 미끄러진 차량이 앞차와 충돌한 사고. 과실비율은 55:45로 산정되었다.',
    referenced: '도로교통법 제19조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2020%EB%8B%A455123',
  },
  {
    case_no: '2017다31245',
    court: '대법원',
    decided_at: '2017-06-08',
    case_type: '민사',
    instance: '3심',
    title: '회전교차로 내 충돌사고',
    holding:
      '회전교차로에 새로 진입하는 차량은 이미 회전 중인 차량의 진행을 방해하지 않도록 양보할 의무를 진다.',
    summary:
      '회전교차로에 진입하던 차량이 이미 회전 중이던 차량과 충돌한 사고. 진입 차량에 65%의 과실이 인정되었다.',
    referenced: '도로교통법 제25조의2',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2017%EB%8B%A431245',
  },
  {
    case_no: '2022가단1123',
    court: '광주지방법원',
    decided_at: '2022-10-21',
    case_type: '민사',
    instance: '1심',
    title: '보행자 신호 무단횡단 사고',
    holding:
      '적색 보행신호에 무단횡단한 보행자의 과실이 주된 원인으로 인정되나, 차량 운전자의 전방주시 및 감속 의무 위반도 별도로 평가된다.',
    summary:
      '적색 보행신호에 무단횡단하던 보행자와 정상 주행 중이던 차량이 충돌한 사고. 차량 운전자에게 30%의 과실이 인정되었다.',
    referenced: '도로교통법 제27조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2022%EA%B0%80%EB%8B%A81123',
  },
  {
    case_no: '2016다77812',
    court: '대법원',
    decided_at: '2016-03-24',
    case_type: '민사',
    instance: '3심',
    title: '음주운전 사고 손해배상 및 형사책임',
    holding:
      '음주운전은 그 자체로 중대한 주의의무 위반이며, 사고 발생에 대한 민사상 책임이 크게 가중되고 별도의 형사상 책임도 병행된다.',
    summary:
      '음주 상태로 운전하던 차량이 정상 주행 중이던 차량과 충돌한 사고. 음주운전 차량에 95%의 과실이 인정되고 별도 형사처벌도 병행되었다.',
    referenced: '도로교통법 제44조',
    full_text: null,
    source_url: 'https://glaw.scourt.go.kr/wsjo/panre/sjo060.do?case_no=2016%EB%8B%A477812',
  },
];

export function findCaseByNo(caseNo: string): CaseDetail | undefined {
  return cases.find((c) => c.case_no === caseNo);
}

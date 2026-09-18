import type { Statute } from '../types/api';

// Mock data shaped like the future GET /api/statutes/{ref_key} response.
export const statutes: Statute[] = [
  {
    ref_key: '도로교통법제5조',
    law_name: '도로교통법',
    article_no: '제5조',
    paragraph_no: '',
    content:
      '도로를 통행하는 보행자, 차마 또는 노면전차의 운전자는 교통안전시설이 표시하는 신호 또는 지시와 경찰공무원등의 신호 또는 지시를 따라야 한다.',
    effective_date: '2024-01-01',
    source_url: 'https://www.law.go.kr/법령/도로교통법/제5조',
  },
  {
    ref_key: '도로교통법제19조',
    law_name: '도로교통법',
    article_no: '제19조',
    paragraph_no: '제1항',
    content:
      '모든 차의 운전자는 같은 방향으로 가고 있는 앞차의 뒤를 따르는 경우에는 앞차가 갑자기 정지하게 되는 경우 그 앞차와의 충돌을 피할 수 있는 필요한 거리를 확보하여야 한다.',
    effective_date: '2024-01-01',
    source_url: 'https://www.law.go.kr/법령/도로교통법/제19조',
  },
  {
    ref_key: '민법제750조',
    law_name: '민법',
    article_no: '제750조',
    paragraph_no: '',
    content: '고의 또는 과실로 인한 위법행위로 타인에게 손해를 가한 자는 그 손해를 배상할 책임이 있다.',
    effective_date: '1960-01-01',
    source_url: 'https://www.law.go.kr/법령/민법/제750조',
  },
];

export function findStatuteByKey(refKey: string): Statute | undefined {
  return statutes.find((s) => s.ref_key === refKey);
}

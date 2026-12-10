// 위저드를 거치지 않고 채팅으로 바로 시작할 때 쓰는 요청.
// 서버 요청 형식(필드 이름)은 그대로 두고, 고르지 않은 선택 항목은 빈 값으로 보낸다.
// 사용자가 적은 문장은 위저드의 '상황 설명'과 같은 description 에 담는다.
import type { ConsultationRequest } from '../types/api';

export function directRequest(text: string): ConsultationRequest {
  return {
    signal: '',
    road_type: '',
    accident_type: '',
    weather: '',
    my_vehicle: '',
    my_movement: '',
    other_vehicle: '',
    other_movement: '',
    has_injury: false,
    description: text.trim(),
  };
}

// Mirrors .claude/api_v1.md exactly. Do not call the real API yet —
// this file only exists so mock data and components share the backend's future shape.

// Each of these also accepts free-form text (via the `(string & {})` widening
// below) because the wizard lets a user type their own words when none of the
// preset options fit their situation — the literals stay for autocomplete/docs,
// but the backend must accept any string here, not just the listed values.
export type SignalState = 'none' | 'green' | 'yellow' | 'red' | 'green_arrow' | 'flashing' | 'unknown' | (string & {});

export type RoadType =
  | 'intersection_signal'
  | 'intersection_no_signal'
  | 'straight_road'
  | 'crosswalk'
  | 'alley'
  | 'parking_lot'
  | 'highway'
  | 'intersection_unprotected'
  | 'roundabout'
  | (string & {});

export type AccidentType =
  | 'rear_end'
  | 'side_impact'
  | 'head_on'
  | 'lane_change'
  | 'right_turn'
  | 'left_turn'
  | 'u_turn'
  | 'reversing'
  | 'pedestrian'
  | 'door_open'
  | 'sideswipe'
  | (string & {});

export type WeatherType = 'clear' | 'rain' | 'snow' | 'fog' | 'icy' | (string & {});

export type MovementType =
  | 'straight'
  | 'left_turn'
  | 'right_turn'
  | 'u_turn'
  | 'stopped'
  | 'reversing'
  | 'lane_change'
  | 'parked'
  | 'starting'
  // 보행자용
  | 'crossing_crosswalk'
  | 'jaywalking'
  | 'on_sidewalk'
  | 'on_roadway'
  | (string & {});

// 번외 질문(조건부)에 쓰는 값. 해당 도로를 고른 경우에만 채워진다.
export type RoadWidth = 'mine_wider' | 'other_wider' | 'similar' | 'unknown' | (string & {});
export type FirstEntry = 'me' | 'other' | 'simultaneous' | 'unknown' | (string & {});
export type Centerline = 'yes' | 'no' | 'unknown' | (string & {});

export type InjuryParty = 'none' | 'me' | 'other' | 'both';
export type Violation =
  | 'drunk'
  | 'speeding'
  | 'centerline_violation'
  | 'signal_violation'
  | 'phone_use'
  | 'unlicensed'
  | 'none';

export type VehicleType =
  | 'car'
  | 'van_bus'
  | 'truck'
  | 'motorcycle'
  | 'bicycle'
  | 'pm'
  | 'pedestrian'
  | (string & {});

export interface ConsultationRequest {
  signal: SignalState;
  road_type: RoadType;
  accident_type: AccidentType;
  weather: WeatherType;
  /** 야간(어두운 시간) 여부. 날씨와 별개로 동시에 해당될 수 있어 따로 묻는다. */
  is_night?: boolean;
  my_vehicle: VehicleType;
  my_movement: MovementType;
  other_vehicle: VehicleType;
  other_movement: MovementType;
  /** 번외 2-1: 신호 없는 교차로에서만. 어느 쪽 도로가 더 넓었는지. */
  road_width?: RoadWidth;
  /** 번외 2-2: 신호 없는 교차로에서만. 누가 먼저 진입했는지. */
  first_entry?: FirstEntry;
  /** 번외 2-1: 직선 도로에서만. 중앙선 유무. */
  centerline?: Centerline;
  /** 누가 다쳤는지. 교특법 쟁점이 상대방 피해 기준이라 '있음/없음'이 아니라 당사자를 묻는다. */
  injury_party?: InjuryParty;
  /** injury_party 에서 계산한 값(없음이면 false). 기존 서버 계약과의 호환용. */
  has_injury: boolean;
  /** 나에게 해당하는 위반·특이 사항(복수 선택). 'none' 은 해당 없음/모름. */
  my_violations?: Violation[];
  /** 상대에게 해당하는 위반·특이 사항(복수 선택). 'none' 은 해당 없음/모름. */
  other_violations?: Violation[];
  /** 위저드에서 더 이상 묻지 않는다(블랙박스 질문 제거). */
  has_dashcam?: boolean;
  description: string;
  /** true면 202로 id만 받고 GET /api/consultations/{id}/stream을 구독한다. 기본값 false. */
  stream?: boolean;
}

export type RefType = 'court_case' | 'statute';
export type VerificationStatus = 'verified_exists' | 'not_found' | 'unverifiable';
export type ConsistencyStatus = 'entailment' | 'neutral' | 'contradiction' | 'not_checked';

// api.md의 응답 예시를 보면 source의 모양이 ref_type에 따라 다르다:
// court_case는 {case_no, court, decided_at, url}, statute는 {law_name, article_no, url}.
export interface CourtCaseSource {
  case_no: string;
  court: string;
  decided_at: string;
  url: string;
}

export interface StatuteSource {
  law_name: string;
  article_no: string;
  url: string;
}

export type CitationSource = CourtCaseSource | StatuteSource;

export interface Citation {
  raw: string;
  ref_type: RefType;
  ref_no: string;
  in_context: boolean;
  verification: VerificationStatus;
  consistency: ConsistencyStatus;
  /** 정합성 판정 확신도. consistency가 not_checked면 null. */
  consistency_score: number | null;
  /** 2단계가 판정한 답변 문장. 실존이 확인되지 않았으면 null. */
  claim_text: string | null;
  char_offset: number;
  /** verified_exists일 때만 채워지고, 그 외에는 null. */
  source: CitationSource | null;
}

export type TrustBand = 'high' | 'medium' | 'low' | 'unverified';
export type ConsultationFlag = 'insufficient_evidence' | 'uncited_claim_detected' | 'gate_partial_failure';

export interface ConsultationResponse {
  consultation_id: string;
  answer: string;
  citations: Citation[];
  trust_score: number;
  trust_band: TrustBand;
  flags: ConsultationFlag[];
  retrieved_count: number;
  disclaimer: string;
  created_at: string;
}

export interface CaseDetail {
  case_no: string;
  court: string;
  decided_at: string;
  case_type: string;
  instance: string;
  title: string;
  holding: string;
  summary: string;
  referenced: string;
  full_text: string | null;
  source_url: string;
}

export interface Statute {
  ref_key: string;
  law_name: string;
  article_no: string;
  paragraph_no: string;
  content: string;
  effective_date: string;
  source_url: string;
}

/** 답변 별점 1~5. (서버가 아직 1/-1 만 받으면 백엔드 수정 필요) */
export type FeedbackRating = 1 | 2 | 3 | 4 | 5;

export interface FeedbackRequest {
  rating: FeedbackRating;
  reason: string;
  is_hallucination: boolean;
}

export type ApiErrorCode = 'VALIDATION_ERROR' | 'NOT_FOUND' | 'LLM_UNAVAILABLE' | 'INTERNAL_ERROR';

export interface ApiErrorResponse {
  error: {
    code: ApiErrorCode;
    message: string;
    detail: unknown;
  };
}

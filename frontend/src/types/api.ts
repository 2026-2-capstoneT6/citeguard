// Mirrors .claude/api_v1.md exactly. Do not call the real API yet —
// this file only exists so mock data and components share the backend's future shape.

// Each of these also accepts free-form text (via the `(string & {})` widening
// below) because the wizard lets a user type their own words when none of the
// preset options fit their situation — the literals stay for autocomplete/docs,
// but the backend must accept any string here, not just the listed values.
export type SignalState = 'none' | 'green' | 'yellow' | 'red' | 'unknown' | (string & {});

export type RoadType =
  | 'intersection_signal'
  | 'intersection_no_signal'
  | 'straight_road'
  | 'crosswalk'
  | 'alley'
  | 'parking_lot'
  | 'highway'
  | 'intersection_unprotected'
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
  | (string & {});

export type WeatherType = 'clear' | 'rain' | 'snow' | 'fog' | 'night' | (string & {});

export type MovementType =
  | 'straight'
  | 'left_turn'
  | 'right_turn'
  | 'u_turn'
  | 'stopped'
  | 'reversing'
  | 'lane_change'
  | 'parked'
  | (string & {});

export type VehicleType = 'car' | 'truck' | 'motorcycle' | 'bicycle' | 'pedestrian' | (string & {});

export interface ConsultationRequest {
  signal: SignalState;
  road_type: RoadType;
  accident_type: AccidentType;
  weather: WeatherType;
  my_vehicle: VehicleType;
  my_movement: MovementType;
  other_vehicle: VehicleType;
  other_movement: MovementType;
  has_injury: boolean;
  has_dashcam: boolean;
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

export interface FeedbackRequest {
  rating: 1 | -1;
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

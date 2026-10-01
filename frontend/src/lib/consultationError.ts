import type { ApiErrorResponse, Citation, ConsultationFlag, TrustBand } from '../types/api';

export type ApiErrorBody = ApiErrorResponse['error'];

export class ConsultationError extends Error {
  readonly apiError: ApiErrorBody;

  constructor(apiError: ApiErrorBody) {
    super(apiError.message);
    this.apiError = apiError;
  }
}

export interface ConsultationCitationsPayload {
  citations: Citation[];
  trust_score: number;
  trust_band: TrustBand;
  flags: ConsultationFlag[];
}

export interface ConsultationStreamHandlers {
  onToken: (text: string) => void;
  onCitations: (payload: ConsultationCitationsPayload) => void;
  onDone: (consultationId: string) => void;
  /** Fired once if the stream fails (SSE `error` event or a dropped connection). No further events follow. */
  onError: (error: ApiErrorBody) => void;
}

import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import ChatPanel from '../components/results/ChatPanel';
import CaseList from '../components/results/CaseList';
import CaseDrawer from '../components/results/CaseDrawer';
import HelpButton from '../components/results/HelpButton';
import { useWizard } from '../context/WizardContext';
import { fetchCase, streamConsultationTokens, type ApiErrorBody, type FollowUpResponse } from '../lib/api';
import type { CaseDetail, Citation, ConsultationResponse } from '../types/api';
import ErrorState from '../components/loading/ErrorState';
import SiteFooter from '../components/layout/SiteFooter';
import styles from './ResultsPage.module.css';

// 공공 법률 DB 에서 확인되지 않는 판례(환각)는 사용자에게 보여주지 않는다.
const isShowable = (c: Citation) => c.verification !== 'not_found';

// Not sent over the stream by the backend (see streamConsultationTokens's doc
// comment) — it's a fixed string there too, so it's safe to hardcode here.
const STANDARD_DISCLAIMER =
  '본 답변은 법률 자문이 아니며 참고용 안내예요. 정확한 판단을 위해서는 변호사 상담을 권장해요.';

interface StreamState {
  answer: string;
  citations: Citation[] | null;
  trust_score: number;
  trust_band: ConsultationResponse['trust_band'];
  flags: ConsultationResponse['flags'];
  done: boolean;
}

const INITIAL_STREAM_STATE: StreamState = {
  answer: '',
  citations: null,
  trust_score: 0,
  trust_band: 'unverified',
  flags: [],
  done: false,
};

export default function ResultsPage() {
  const navigate = useNavigate();
  const { isComplete, asRequest, consultationId, setConsultationId, reset } = useWizard();
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [stream, setStream] = useState<StreamState>(INITIAL_STREAM_STATE);
  const [error, setError] = useState<ApiErrorBody | null>(null);
  // 판례 원문(판시사항·판결요지). 인용이 확인된 판례만 GET /api/cases 로 가져와 ref_no 로 보관한다.
  const [caseDetails, setCaseDetails] = useState<Record<string, CaseDetail>>({});

  useEffect(() => {
    if (!isComplete) {
      navigate('/wizard', { replace: true });
      return;
    }
    if (!consultationId) {
      // No handshake id yet (e.g. direct navigation to /results) — redo it via /loading.
      navigate('/loading', { replace: true });
      return;
    }

    setStream(INITIAL_STREAM_STATE);
    setCaseDetails({});
    setError(null);

    const request = asRequest();
    const cancel = streamConsultationTokens(consultationId, request!, {
      onToken: (text) => setStream((s) => ({ ...s, answer: s.answer + text })),
      onCitations: (payload) => setStream((s) => ({ ...s, ...payload })),
      onDone: () => setStream((s) => ({ ...s, done: true })),
      onError: setError,
    });

    return cancel;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isComplete, consultationId]);

  useEffect(() => {
    if (!stream.citations) return;
    let cancelled = false;
    for (const c of stream.citations) {
      if (c.ref_type !== 'court_case' || c.verification !== 'verified_exists') continue;
      // 합쳐진 사건번호 판례는 ref_no 로 못 찾으므로 Gate 가 알려 준 DB 의 case_no 를 우선 쓴다.
      const lookup = c.source && 'case_no' in c.source && c.source.case_no ? c.source.case_no : c.ref_no;
      fetchCase(lookup).then((detail) => {
        if (!cancelled && detail) setCaseDetails((prev) => ({ ...prev, [c.ref_no]: detail }));
      });
    }
    return () => {
      cancelled = true;
    };
  }, [stream.citations]);

  // 후속 질문이 새로 인용한 판례를 '관련 판례' 목록에도 합친다(같은 사건번호는 한 번만).
  const handleFollowUp = (reply: FollowUpResponse) => {
    setStream((s) => {
      const have = new Set((s.citations ?? []).map((c) => `${c.ref_type}:${c.ref_no}`));
      const added = reply.citations.filter(isShowable).filter((c) => !have.has(`${c.ref_type}:${c.ref_no}`));
      return added.length ? { ...s, citations: [...(s.citations ?? []), ...added] } : s;
    });
  };

  if (!isComplete || !consultationId) return null;

  const response: ConsultationResponse = {
    consultation_id: consultationId,
    answer: stream.answer,
    citations: (stream.citations ?? []).filter(isShowable),
    trust_score: stream.trust_score,
    trust_band: stream.trust_band,
    flags: stream.flags,
    retrieved_count: (stream.citations ?? []).filter(isShowable).length,
    disclaimer: STANDARD_DISCLAIMER,
    created_at: new Date().toISOString(),
  };

  // 판례 상세 창 왼쪽 목록: 같은 사건번호는 한 번만
  const uniqueCases = response.citations.filter(
    (c, i, arr) => c.ref_type === 'court_case' && arr.findIndex((x) => x.ref_type === 'court_case' && x.ref_no === c.ref_no) === i,
  );

  const handleReset = () => {
    reset();
    navigate('/');
  };

  if (error) {
    return (
      <AppShell variant="dark" hideSituation>
        <ErrorState
          code={error.code}
          message={error.message}
          // The stream id is single-use, so retrying redoes the handshake on /loading.
          onRetry={() => {
            setConsultationId(null);
            navigate('/loading');
          }}
          onBack={() => navigate('/wizard')}
        />
        <SiteFooter />
      </AppShell>
    );
  }

  return (
    <AppShell
      variant="dark"
      hideSituation
      actions={
        <div className={styles.headerActions}>
          <HelpButton className={styles.resetBtn} />
          <button type="button" className={styles.resetBtn} onClick={handleReset}>
            처음부터 다시 입력하기
          </button>
        </div>
      }
    >
      <div className={styles.results}>
        <div className={styles.grid}>
          <ChatPanel
            response={response}
            onCitationClick={setSelectedCitation}
            onFollowUp={handleFollowUp}
            streaming={!stream.done}
          />
          <CaseList
            citations={response.citations}
            caseDetails={caseDetails}
            onSelect={setSelectedCitation}
            loading={stream.citations === null}
          />
        </div>
      </div>

      <CaseDrawer
        citation={selectedCitation}
        caseDetail={selectedCitation?.ref_type === 'court_case' ? caseDetails[selectedCitation.ref_no] : undefined}
        checkedAt={response.created_at}
        onClose={() => setSelectedCitation(null)}
        cases={uniqueCases}
        caseDetails={caseDetails}
        onSelect={setSelectedCitation}
      />
    </AppShell>
  );
}

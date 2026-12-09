import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import ChatPanel from '../components/results/ChatPanel';
import CaseList, { type CaseGroup, type CiteHover } from '../components/results/CaseList';
import HelpButton from '../components/results/HelpButton';
import Coachmark from '../components/coachmark/Coachmark';
import { COACH_SEEN_KEY, COACH_STEPS } from '../data/coachSteps';
import { buildCaseNumbers, countMentions, jumpToCitation, uniqueCourtCases } from '../lib/citationIndex';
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
  const [hover, setHover] = useState<CiteHover | null>(null);
  const [coachOpen, setCoachOpen] = useState(false);
  const [stream, setStream] = useState<StreamState>(INITIAL_STREAM_STATE);
  const [error, setError] = useState<ApiErrorBody | null>(null);
  // 후속 질문별로 그 답변이 인용한 판례 (질문 순서대로)
  const [baseCitations, setBaseCitations] = useState<Citation[]>([]);
  const [followSets, setFollowSets] = useState<{ question: string; answer: string; citations: Citation[] }[]>([]);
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
    setFollowSets([]);
    setBaseCitations([]);
    setError(null);

    const request = asRequest();
    const cancel = streamConsultationTokens(consultationId, request!, {
      onToken: (text) => setStream((s) => ({ ...s, answer: s.answer + text })),
      onCitations: (payload) => {
        setBaseCitations(payload.citations);
        setStream((s) => ({ ...s, ...payload }));
      },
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
  // 질문별 목록에는 이전에 나왔던 판례라도 이번 답변이 인용했으면 그대로 포함한다.
  const handleFollowUp = (reply: FollowUpResponse, question: string) => {
    setFollowSets((prev) => [...prev, { question, answer: reply.answer, citations: reply.citations.filter(isShowable) }]);
    setStream((s) => {
      const have = new Set((s.citations ?? []).map((c) => `${c.ref_type}:${c.ref_no}`));
      const added = reply.citations.filter(isShowable).filter((c) => !have.has(`${c.ref_type}:${c.ref_no}`));
      return added.length ? { ...s, citations: [...(s.citations ?? []), ...added] } : s;
    });
  };

  // 첫 방문이면 답변이 다 나온 뒤 코치마크를 한 번 보여준다. (저장소를 못 쓰는 환경에서는 건너뜀)
  useEffect(() => {
    if (!stream.done) return;
    try {
      if (localStorage.getItem(COACH_SEEN_KEY)) return;
    } catch {
      return;
    }
    setCoachOpen(true);
  }, [stream.done]);

  const closeCoach = () => {
    setCoachOpen(false);
    try {
      localStorage.setItem(COACH_SEEN_KEY, '1');
    } catch {
      /* 저장 못 해도 도움말 동작에는 영향 없음 */
    }
  };

  // 판례를 열면 목록 대신 오른쪽 패널 안에서 상세를 보여주고, 강조는 끈다.
  const openCitation = (citation: Citation) => {
    setSelectedCitation(citation);
    setHover(null);
  };
  const hoverFromChat = useCallback(
    (ref: string | null) => setHover(ref ? { ref, from: 'chat' } : null),
    [],
  );
  const hoverFromList = useCallback(
    (ref: string | null) => setHover(ref ? { ref, from: 'list' } : null),
    [],
  );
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

  // 본문 칩과 오른쪽 카드가 같은 번호를 쓰도록 한 곳에서 만든다.
  const numbers = buildCaseNumbers(response.citations);
  const mentions = Object.fromEntries(
    uniqueCourtCases(response.citations).map((c) => [c.ref_no, countMentions(response.answer, c.ref_no)]),
  );

  // 오른쪽 '관련 판례'를 질문별로 묶는다: 처음 상담 → 추가 질문 1, 2, …
  const groups: CaseGroup[] = [
    { label: '처음 상담', answerNo: 0, mentions, citations: baseCitations.filter(isShowable) },
    ...followSets.map((f, i) => ({
      label: f.question,
      answerNo: i + 1,
      mentions: Object.fromEntries(uniqueCourtCases(f.citations).map((c) => [c.ref_no, countMentions(f.answer, c.ref_no)])),
      citations: f.citations,
    })),
  ];

  // 처음부터 다시 입력: 답을 비우고 위저드 첫 질문으로 간다. 면책 안내는 이미 확인했으니 다시 띄우지 않는다.
  const handleReset = () => {
    reset();
    navigate('/wizard', { state: { acknowledged: true } });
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
      actions={<HelpButton className={styles.resetBtn} onClick={() => setCoachOpen(true)} />}
    >
      <div className={styles.results}>
        <div className={styles.grid}>
          <ChatPanel
            response={response}
            onCitationClick={openCitation}
            onFollowUp={handleFollowUp}
            streaming={!stream.done}
            numbers={numbers}
            activeRef={hover?.ref ?? null}
            onHoverRef={hoverFromChat}
            onReset={handleReset}
          />
          <CaseList
            citations={response.citations}
            groups={groups}
            caseDetails={caseDetails}
            numbers={numbers}
            mentions={mentions}
            selected={selectedCitation}
            hover={hover}
            onHover={hoverFromList}
            onSelect={openCitation}
            onBack={() => setSelectedCitation(null)}
            onJump={jumpToCitation}

            loading={stream.citations === null}
          />
        </div>
      </div>

      <Coachmark steps={COACH_STEPS} open={coachOpen} onClose={closeCoach} />
    </AppShell>
  );
}

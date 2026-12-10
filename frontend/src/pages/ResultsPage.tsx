import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import ChatPanel from '../components/results/ChatPanel';
import { deleteSession, getSession, loadSessions, saveSession, sessionTitleOf, type SavedMessage, type SavedSession } from '../lib/sessionStore';
import CaseList, { type CaseGroup, type CiteHover } from '../components/results/CaseList';
import Coachmark from '../components/coachmark/Coachmark';
import { COACH_SEEN_KEY, COACH_STEPS } from '../data/coachSteps';
import { buildCaseNumbers, countMentions, jumpToCitation, uniqueCourtCases } from '../lib/citationIndex';
import { useWizard } from '../context/WizardContext';
import { directRequest } from '../lib/directChat';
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

// 좁은 화면(모바일)에서는 판례 패널이 화면 전체를 덮으므로 기본은 닫아 둔다.
const isNarrow = () => window.matchMedia('(max-width: 860px)').matches;

export default function ResultsPage() {
  const navigate = useNavigate();
  const { answers, isComplete, asRequest, consultationId, setConsultationId, reset, restore } = useWizard();
  // 지난 상담(이 브라우저에 저장된 것). 사이드바 '상담 내역'에 보여준다.
  const [sessions, setSessions] = useState<SavedSession[]>(loadSessions);
  // 화면의 답변·인용이 어느 상담 것인지. 상담을 바꾸는 순간 옛 내용이 새 번호로 저장되지 않게 막는다.
  const [loadedId, setLoadedId] = useState<string | null>(null);
  // 채팅 패널이 알려 주는 추가 질문·답변 (어느 상담 것인지 함께 기억)
  const [chat, setChat] = useState<{ id: string; list: SavedMessage[] } | null>(null);
  // 저장된 상담을 열 때 채팅 패널에 처음 넣어 줄 추가 질문·답변
  const initialMessages = useMemo(
    () => (consultationId ? (getSession(consultationId)?.followUps ?? []) : []),
    [consultationId],
  );
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [hover, setHover] = useState<CiteHover | null>(null);
  const [coachOpen, setCoachOpen] = useState(false);
  // 오른쪽 '관련 판례' 사이드바. 아이콘으로 여닫고, 본문의 판례 칩을 누르면 자동으로 열린다.
  const [casesOpen, setCasesOpen] = useState(() => !isNarrow());

  // 스크롤바는 평소에는 숨기고, 스크롤하는 동안에만 잠깐 보여준다(스크롤이 멈추면 다시 숨김).
  useEffect(() => {
    const timers = new WeakMap<HTMLElement, number>();
    const onScroll = (e: Event) => {
      const el = e.target;
      if (!(el instanceof HTMLElement)) return;
      el.setAttribute('data-scrolling', '');
      window.clearTimeout(timers.get(el));
      timers.set(
        el,
        window.setTimeout(() => el.removeAttribute('data-scrolling'), 800),
      );
    };
    document.addEventListener('scroll', onScroll, true);
    return () => document.removeEventListener('scroll', onScroll, true);
  }, []);
  const [stream, setStream] = useState<StreamState>(INITIAL_STREAM_STATE);
  const [error, setError] = useState<ApiErrorBody | null>(null);
  // 후속 질문별로 그 답변이 인용한 판례 (질문 순서대로)
  const [baseCitations, setBaseCitations] = useState<Citation[]>([]);
  const [followSets, setFollowSets] = useState<{ question: string; answer: string; citations: Citation[] }[]>([]);
  // 판례 원문(판시사항·판결요지). 인용이 확인된 판례만 GET /api/cases 로 가져와 ref_no 로 보관한다.
  const [caseDetails, setCaseDetails] = useState<Record<string, CaseDetail>>({});

  useEffect(() => {
    // 채팅으로 바로 시작한 상담은 위저드 답이 없어도 결과 화면을 연다.
    const direct = answers.direct === true && !!consultationId;
    if (!isComplete && !direct) {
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
    setSelectedCitation(null);
    setLoadedId(consultationId);

    // 이미 저장된 상담이면 서버에 다시 묻지 않고 저장된 내용을 그대로 보여준다(스트림 번호는 한 번만 쓸 수 있다).
    const saved = getSession(consultationId);
    if (saved) {
      setBaseCitations(saved.baseCitations);
      setFollowSets(saved.followSets);
      setStream({
        answer: saved.answer,
        citations: saved.citations,
        trust_score: saved.trust_score,
        trust_band: saved.trust_band,
        flags: saved.flags,
        done: true,
      });
      return;
    }

    const request = asRequest() ?? directRequest(answers.description ?? '');
    const cancel = streamConsultationTokens(consultationId, request, {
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

  // 답변이 다 나오면 이 상담을 브라우저에 저장하고, 추가 질문이 오갈 때마다 갱신한다.
  useEffect(() => {
    if (!consultationId || loadedId !== consultationId || !stream.done || error) return;
    saveSession({
      id: consultationId,
      title: sessionTitleOf(answers),
      answers,
      answer: stream.answer,
      citations: stream.citations ?? [],
      baseCitations,
      trust_score: stream.trust_score,
      trust_band: stream.trust_band,
      flags: stream.flags,
      followUps: chat?.id === consultationId ? chat.list : initialMessages,
      followSets,
    });
    setSessions(loadSessions());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consultationId, loadedId, stream, baseCitations, followSets, chat, error]);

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
    setCasesOpen(true);
  };
  const hoverFromChat = useCallback(
    (ref: string | null) => setHover(ref ? { ref, from: 'chat' } : null),
    [],
  );
  const hoverFromList = useCallback(
    (ref: string | null) => setHover(ref ? { ref, from: 'list' } : null),
    [],
  );
  if ((!isComplete && !answers.direct) || !consultationId) return null;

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
    <AppShell variant="dark" hideSituation hideTopbar>
      <div className={styles.results}>
        <button
          type="button"
          className={`${styles.casesToggle} ${casesOpen ? styles.casesToggleOn : ''}`}
          aria-label={casesOpen ? '관련 판례 닫기' : '관련 판례 열기'}
          title={casesOpen ? '관련 판례 닫기' : '관련 판례 열기'}
          aria-expanded={casesOpen}
          onClick={() => setCasesOpen((v) => !v)}
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <rect x="3" y="4" width="18" height="16" rx="3" />
            <path d="M15 4v16" />
          </svg>
        </button>
        <div className={`${styles.grid} ${casesOpen ? '' : styles.casesClosed}`}>
          <ChatPanel
            key={consultationId}
            initialFollowUps={initialMessages}
            onMessagesChange={(list) => setChat({ id: consultationId, list })}
            sessions={sessions}
            onOpenSession={(id) => {
              const saved = getSession(id);
              if (saved) restore(saved.answers, saved.id);
            }}
            onDeleteSession={(id) => {
              deleteSession(id);
              setSessions(loadSessions());
            }}
            response={response}
            onCitationClick={openCitation}
            onFollowUp={handleFollowUp}
            streaming={!stream.done}
            numbers={numbers}
            activeRef={hover?.ref ?? null}
            onHoverRef={hoverFromChat}
            onReset={handleReset}
            onHelp={() => {
              if (!isNarrow()) setCasesOpen(true);
              setCoachOpen(true);
            }}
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
            onJump={(...args: Parameters<typeof jumpToCitation>) => {
              // 좁은 화면: 판례 패널이 채팅을 가리고 있으므로 닫고 나서 인용 위치로 간다.
              if (isNarrow()) setCasesOpen(false);
              return jumpToCitation(...args);
            }}

            loading={stream.citations === null}
          />
        </div>
      </div>

      <Coachmark steps={COACH_STEPS} open={coachOpen} onClose={closeCoach} />
    </AppShell>
  );
}

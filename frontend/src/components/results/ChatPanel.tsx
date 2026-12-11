import { Fragment, useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { splitAnswer, type AnswerSection } from '../../lib/splitAnswer';
import SummaryPanel from '../wizard/SummaryPanel';
import RatingBar from './RatingBar';
import { makeCitationComponents } from './linkifyCitations';
import ReactMarkdown from 'react-markdown';
import { Link } from 'react-router-dom';
import type { Citation, ConsultationResponse } from '../../types/api';
import { ConsultationError, sendFollowUp, type FollowUpResponse } from '../../lib/api';
import { uniqueCourtCases } from '../../lib/citationIndex';
import { newId } from '../../lib/newId';
import { MESSENGER_STYLE } from './messengerStyle';
import AccidentDiagram from '../diagram/AccidentDiagram';
import { useWizard } from '../../context/WizardContext';
import { sessionTitleOf } from '../../lib/sessionStore';
import ConfirmDialog from '../ui/ConfirmDialog';
import styles from './ChatPanel.module.css';

export interface ChatMessage {
  id: string;
  role: 'user' | 'ai';
  text: string;
  time: string;
  /** 후속 답변이 인용한 판례·법령 (검증 결과 포함) */
  citations?: Citation[];
  /** 이어서 물어볼 만한 질문 (답변 아래 칩) */
  suggestions?: string[];
  /** AI 답변마다 랜덤으로 고른 캐릭터 이미지 */
  avatar?: string;
}

interface ChatPanelProps {
  response: ConsultationResponse;
  onCitationClick: (citation: Citation) => void;
  /** 후속 질문의 인용 판례를 결과 화면(관련 판례 목록·서랍)에 합치도록 알린다. */
  onFollowUp?: (response: FollowUpResponse, question: string) => void;
  /** True while the answer is still streaming in — hides not-yet-final sections and locks the composer. */
  streaming?: boolean;
  /** 판례 ref_no → 번호. 오른쪽 '관련 판례' 카드와 같은 번호를 본문 칩에 붙인다. */
  numbers?: Map<string, number>;
  /** 지금 강조할 판례(본문 칩 또는 오른쪽 카드에서 마우스가 올라간 것) */
  activeRef?: string | null;
  onHoverRef?: (refNo: string | null) => void;
  /** '처음부터 입력하기'를 확인한 뒤 호출 */
  onReset?: () => void;
  /** 사이드바의 '도움말'을 누르면 호출 (없으면 버튼을 그리지 않는다) */
  onHelp?: () => void;
  /** 저장된 상담을 다시 열 때 처음부터 보여 줄 추가 질문·답변 */
  initialFollowUps?: ChatMessage[];
  /** 추가 질문·답변이 바뀔 때마다 알린다(상담 저장용) */
  onMessagesChange?: (messages: ChatMessage[]) => void;
  /** 사이드바 '상담 내역'에 보일 지난 상담들 (최근 것이 위) */
  sessions?: { id: string; title: string }[];
  onOpenSession?: (id: string) => void;
  onDeleteSession?: (id: string) => void;
}

/** 추가 질문을 이만큼 하면 '이 답변이 도움이 되었나요?'를 보여준다 */
const RATING_AFTER_QUESTIONS = 2;

const NO_NUMBERS = new Map<string, number>();
const NO_CITATIONS: Citation[] = [];
const NO_SESSIONS: { id: string; title: string }[] = [];
const AI_AVATARS = ['/characters/dragon1.png', '/characters/dragon2.png', '/characters/dragon3.png'];

function randomAvatar() {
  return AI_AVATARS[Math.floor(Math.random() * AI_AVATARS.length)];
}

/** 추가 답변도 첫 답변처럼 소제목마다 말풍선으로 나눈다. 맨 앞 결론 한 줄은 제목 없이 굵은 본문으로 둔다. */
function splitFollowUp(text: string): AnswerSection[] {
  const parts = splitAnswer(text);
  if (parts.length === 0) return [{ title: null, body: text }];
  const [first, ...rest] = parts;
  // 맨 앞 일반 문단('상황 요약')이거나, 소제목처럼 보이지만 본문이 없는 첫 굵은 줄 = 결론 한 줄
  if (first.title === '상황 요약' && !text.trimStart().startsWith('**상황 요약')) return [{ title: null, body: first.body }, ...rest];
  if (first.title && !first.body.trim()) return [{ title: null, body: `**${first.title}**` }, ...rest];
  return parts;
}

function nowLabel() {
  return new Date().toLocaleTimeString('ko-KR', { hour: 'numeric', minute: '2-digit' });
}

/** KakaoTalk-style row: avatar + name only on the first bubble of a group, time beside the last one. */
function AiRow({
  first = true,
  avatar,
  time,
  answer,
  children,
}: {
  first?: boolean;
  avatar: string;
  time?: string;
  /** 몇 번째 답변인지 (0 = 처음 상담, 1~ = 추가 질문). 판례 카드에서 해당 답변으로 이동할 때 쓴다. */
  answer?: number;
  children: ReactNode;
}) {
  return (
    <div className={styles.msg} data-answer={answer}>
      <div className={styles.avatarCol}>
        {first && (
          <img className={styles.aiIcon} src={avatar} alt="" aria-hidden="true" />
        )}
      </div>
      <div className={styles.msgCol}>
        <div className={styles.bubbleRow}>
          <div className={styles.msgBody}>{children}</div>
          {time && <span className={styles.time}>{time}</span>}
        </div>
      </div>
    </div>
  );
}

/** 후속 답변 본문. 컴포넌트를 한 번만 만들어 두어 호버로 다시 그려져도 인용 버튼이 유지된다. */
function FollowUpMarkdown({
  text,
  citations,
  onClick,
  options,
}: {
  text: string;
  citations: Citation[];
  onClick: (c: Citation) => void;
  options: Parameters<typeof makeCitationComponents>[3];
}) {
  const components = useMemo(
    () => makeCitationComponents(citations, onClick, styles.inlineCite, options),
    [citations, onClick, options],
  );
  return <ReactMarkdown components={components}>{text}</ReactMarkdown>;
}

export default function ChatPanel({
  response,
  onCitationClick,
  onFollowUp,
  streaming = false,
  numbers = NO_NUMBERS,
  activeRef = null,
  onHoverRef,
  onReset,
  onHelp,
  initialFollowUps,
  onMessagesChange,
  sessions = NO_SESSIONS,
  onOpenSession,
  onDeleteSession,
}: ChatPanelProps) {
  const [resetAsk, setResetAsk] = useState(false);
  // 왼쪽 사이드바: 펼치면 아이콘+이름, 접으면 아이콘만. 시작 화면의 예시 창(onReset 없음)과 좁은 화면에서는 접힌 채로 시작한다.
  const [sideOpen, setSideOpen] = useState(() => !!onReset && window.innerWidth >= 1100);
  const { answers } = useWizard();
  const [followUps, setFollowUps] = useState<ChatMessage[]>(() => initialFollowUps ?? []);
  // 추가 질문·답변이 바뀌면 부모에 알려 상담을 다시 저장하게 한다.
  const reportMessages = useRef(onMessagesChange);
  useEffect(() => {
    reportMessages.current = onMessagesChange;
  });
  useEffect(() => {
    reportMessages.current?.(followUps);
  }, [followUps]);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState(false);
  const [startedAt] = useState(nowLabel);
  const [mainAvatar] = useState(randomAvatar);
  // 사이드바의 '상담 내역' 목록. 처음부터 펼쳐 두고, 제목을 누르면 접힌다.
  const [historyOpen, setHistoryOpen] = useState(true);
  const [inputOpen, setInputOpen] = useState(false);
  const inputWrapRef = useRef<HTMLDivElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [matchIdx, setMatchIdx] = useState(0);
  const [matchCount, setMatchCount] = useState(0);
  const rangesRef = useRef<Range[]>([]);
  const [pendingAvatar, setPendingAvatar] = useState(AI_AVATARS[0]);
  // 마크다운 컴포넌트의 정체성이 렌더마다 바뀌면 본문이 통째로 다시 그려져 클릭(mousedown→mouseup) 사이에
  // 버튼이 교체된다. 그래서 최신 값은 ref 로 읽고, 컴포넌트는 인용 목록이 실제로 바뀔 때만 다시 만든다.
  const latest = useRef({ onCitationClick, onHoverRef, numbers });
  useEffect(() => {
    latest.current = { onCitationClick, onHoverRef, numbers };
  });
  const citeOptions = useMemo(
    () => ({
      numbers: { get: (ref: string) => latest.current.numbers.get(ref) },
      onHover: (ref: string | null) => latest.current.onHoverRef?.(ref),
      badgeClassName: styles.citeNum,
    }),
    [],
  );
  const stableClick = useCallback((c: Citation) => latest.current.onCitationClick(c), []);
  const citationsKey = response.citations.map((c) => `${c.ref_type}:${c.ref_no}`).join('|');
  const mdComponents = useMemo(
    () => makeCitationComponents(response.citations, stableClick, styles.inlineCite, citeOptions),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [citationsKey, stableClick, citeOptions],
  );
  const sections = useMemo(() => splitAnswer(response.answer), [response.answer]);

  const firstCase = uniqueCourtCases(response.citations)[0];
  const userQuestions = followUps.filter((m) => m.role === 'user');
  // 사이드바 '상담 내역'에 보일 이 상담의 제목
  const sessionTitle = useMemo(() => sessionTitleOf(answers), [answers]);
  // 지금 상담은 저장 전(답변이 나오는 중)에도 목록 맨 위에 보이게 한다.
  const currentId = response.consultation_id;
  const sessionRows = sessions.some((x) => x.id === currentId)
    ? sessions
    : [{ id: currentId, title: sessionTitle }, ...sessions];
  // 성공한 추가 답변에 1, 2, … 번호를 매긴다 (오른쪽 '추가 질문 n' 묶음과 같은 번호)
  const answerNos = new Map<string, number>();
  followUps.forEach((m) => {
    if (m.role === 'ai' && m.citations) answerNos.set(m.id, answerNos.size + 1);
  });

  // 오른쪽 카드에서 강조 중인 판례와 같은 본문 칩을 함께 강조한다.
  // (마크다운 컴포넌트를 다시 만들면 본문이 통째로 다시 그려지므로 DOM 속성만 바꾼다.)
  useEffect(() => {
    const log = logRef.current;
    if (!log) return;
    log.querySelectorAll<HTMLElement>('[data-cite-ref]').forEach((el) => {
      if (activeRef && el.dataset.citeRef === activeRef) el.setAttribute('data-active', 'true');
      else el.removeAttribute('data-active');
    });
  }, [activeRef, response.answer, followUps, streaming]);

  // 입력 정보 팝업: 바깥을 누르거나 Esc 를 누르면 닫는다.
  useEffect(() => {
    if (!inputOpen) return;
    const onDown = (e: MouseEvent) => {
      const t = e.target as Element;
      if (!inputWrapRef.current?.contains(t) && !t.closest('[data-input-menu]')) setInputOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setInputOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [inputOpen]);

  /** 히스토리 항목을 누르면 해당 질문 위치로 스크롤한다. id 없이 호출하면 맨 위(AI 종합 분석)로 이동. */
  const scrollToQuestion = (id?: string) => {
    const log = logRef.current;
    if (!log) return;
    const target = id
      ? log.querySelector<HTMLElement>('[data-msg-id="' + id + '"]')
      : (log.firstElementChild as HTMLElement | null);
    // 채팅 영역이 따로 스크롤되든, 페이지 전체가 스크롤되든 알아서 해당 위치로 이동한다.
    target?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  // 검색: 대화 영역의 텍스트에서 검색어를 찾아 CSS Custom Highlight 로 표시한다 (DOM 은 건드리지 않음).
  useEffect(() => {
    const log = logRef.current;
    const word = query.trim().toLowerCase();
    const registry = typeof CSS !== 'undefined' ? CSS.highlights : undefined;
    const ranges: Range[] = [];
    if (log && word && searchOpen) {
      const walker = document.createTreeWalker(log, NodeFilter.SHOW_TEXT);
      for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const text = (node.textContent ?? '').toLowerCase();
        for (let at = text.indexOf(word); at !== -1; at = text.indexOf(word, at + word.length)) {
          const range = new Range();
          range.setStart(node, at);
          range.setEnd(node, at + word.length);
          ranges.push(range);
        }
      }
    }
    rangesRef.current = ranges;
    setMatchCount(ranges.length);
    setMatchIdx(0);
    if (registry) {
      if (ranges.length) registry.set('chat-search', new Highlight(...ranges));
      else registry.delete('chat-search');
    }
  }, [query, searchOpen, followUps, response.answer, streaming]);

  // 현재 선택된 검색 결과를 강조하고 화면 가운데로 스크롤한다.
  useEffect(() => {
    const registry = typeof CSS !== 'undefined' ? CSS.highlights : undefined;
    const current = rangesRef.current[matchIdx];
    if (!registry) return;
    if (!current) {
      registry.delete('chat-search-current');
      return;
    }
    registry.set('chat-search-current', new Highlight(current));
    current.startContainer.parentElement?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [matchIdx, matchCount, query]);

  useEffect(
    () => () => {
      CSS.highlights?.delete('chat-search');
      CSS.highlights?.delete('chat-search-current');
    },
    [],
  );

  const stepMatch = (dir: 1 | -1) => {
    if (!matchCount) return;
    setMatchIdx((i) => (i + dir + matchCount) % matchCount);
  };

  const closeSearch = () => {
    setSearchOpen(false);
    setQuery('');
  };

  const handleSend = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion(draft);
  };

  /** 입력창 전송과 '이어서 물어볼 질문' 칩이 함께 쓴다. */
  const submitQuestion = async (text: string) => {
    const value = text.trim();
    if (!value || pending || streaming) return;

    const userMsg: ChatMessage = { id: newId(), role: 'user', text: value, time: nowLabel() };
    const history = followUps.map((m) => ({ role: m.role, text: m.text }));
    setFollowUps((prev) => [...prev, userMsg]);
    setDraft('');
    const avatar = randomAvatar();
    setPendingAvatar(avatar);
    setPending(true);

    try {
      const reply = await sendFollowUp(response.consultation_id, value, history);
      setFollowUps((prev) => [
        ...prev,
        { id: newId(), role: 'ai', text: reply.answer, time: nowLabel(), citations: reply.citations.filter((c) => c.verification !== 'not_found'), suggestions: reply.suggestions, avatar },
      ]);
      onFollowUp?.(reply, value);
    } catch (err) {
      const message = err instanceof ConsultationError ? err.message : '답변을 가져오지 못했어요. 잠시 후 다시 시도해주세요.';
      setFollowUps((prev) => [...prev, { id: newId(), role: 'ai', text: message, time: nowLabel(), avatar }]);
    } finally {
      setPending(false);
    }
  };

  return (
    <div className={`${styles.panel} ${MESSENGER_STYLE ? styles.messenger : ''} ${sideOpen ? styles.sideOpen : ''} ${onReset ? styles.app : ''}`}>
      {/* 좁은 화면 전용: 위쪽 한 줄(메뉴 버튼 + 이름). 메뉴는 왼쪽에서 화면의 2/3 폭으로 채팅 위에 덮여 나온다. */}
      {onReset && (
        <>
          <div className={styles.mobileBar}>
            <button type="button" className={styles.mobileMenuBtn} aria-label="메뉴 열기" aria-expanded={sideOpen} onClick={() => setSideOpen(true)}>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 7h16M4 12h16M4 17h16" />
              </svg>
            </button>
            <Link to="/" className={styles.mobileBrand}>
              <img src="/logo.png" alt="" className={styles.sideLogo} />
              CiteGuard
            </Link>
          </div>
          {sideOpen && <div className={styles.sideBackdrop} onClick={() => setSideOpen(false)} aria-hidden="true" />}
        </>
      )}
      <div
        className={styles.panelHead}
        // 좁은 화면: 메뉴에서 항목을 고르면 메뉴를 닫는다('상담 내역' 펼치기 버튼은 제외).
        onClick={(e) => {
          if (!onReset || !window.matchMedia('(max-width: 860px)').matches) return;
          const hit = (e.target as Element).closest('button, a');
          if (hit && !hit.matches('[data-coach="history"]') && !hit.matches('[aria-label$="상담 기록 지우기"]')) setSideOpen(false);
        }}
      >
        <div className={styles.sideTop}>
          <Link to="/" className={styles.sideBrand}>
            <img src="/logo.png" alt="" className={styles.sideLogo} />
            CiteGuard
          </Link>
          <button
            type="button"
            className={styles.sideToggle}
            aria-label={sideOpen ? '메뉴 접기' : '메뉴 펼치기'}
            title={sideOpen ? '메뉴 접기' : '메뉴 펼치기'}
            aria-expanded={sideOpen}
            onClick={() => setSideOpen((v) => !v)}
          >
            {/* 접힌 상태에서는 로고를 보여 주고, 마우스를 올리면 펼치기 아이콘으로 바뀐다 */}
            <img src="/logo.png" alt="" className={styles.sideToggleLogo} />
            <svg className={styles.sideToggleIcon} width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="4" width="18" height="16" rx="3" />
              <path d="M9 4v16" />
            </svg>
          </button>
        </div>
        <div className={styles.sideHeading}>
          <h2>AI 법률 상담</h2>
          <div className={styles.count}>판례와 법령에 근거해 답변해요</div>
        </div>
        {/* 새 상담 · 입력 정보 · 검색 · 상담 내역 · (맨 아래) 도움말 */}
        <div className={styles.headBtns}>
          {onReset && (
            <button
              type="button"
              className={styles.historyBtn}
              data-coach="reset"
              aria-label="처음부터 다시 입력하기"
              title="새 상담"
              aria-haspopup="dialog"
              onClick={() => {
                setResetAsk(true);
                setSearchOpen(false);
                setInputOpen(false);
              }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 5v14M5 12h14" />
              </svg>
              <span className={styles.sideLabel}>새 상담</span>
            </button>
          )}
          <div ref={inputWrapRef} className={styles.inputWrap}>
            <button
              type="button"
              className={styles.historyBtn}
              data-coach="input"
              aria-label="내가 입력한 정보 보기"
              title="입력 정보"
              aria-expanded={inputOpen}
              onClick={() => {
                setInputOpen((v) => !v);
                setSearchOpen(false);
              }}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="5" y="4" width="14" height="17" rx="2" />
                <path d="M9 4V3h6v1" />
                <path d="M9 10h6M9 14h6M9 18h3" />
              </svg>
              <span className={styles.sideLabel}>입력 정보</span>
            </button>
          </div>
          <button
            type="button"
            className={styles.historyBtn}
            data-coach="search"
            aria-label="대화 검색"
            title="대화 검색"
            aria-expanded={searchOpen}
            onClick={() => (searchOpen ? closeSearch() : (setSearchOpen(true), setInputOpen(false)))}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round">
              <circle cx="10.5" cy="10.5" r="6.5" />
              <path d="M15.5 15.5L21 21" />
            </svg>
            <span className={styles.sideLabel}>대화 검색</span>
          </button>
          <button
            type="button"
            className={styles.historyBtn}
            data-coach="history"
            aria-label="상담 내역"
            title="상담 내역"
            aria-expanded={historyOpen}
            onClick={() => {
              // 접힌 사이드바에서 누르면 사이드바를 펼치면서 목록을 보여준다.
              if (!sideOpen) {
                setSideOpen(true);
                setHistoryOpen(true);
              } else {
                setHistoryOpen((v) => !v);
              }
            }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="8.5" />
              <path d="M12 7.5V12l3 2" />
            </svg>
            <span className={styles.sideLabel}>상담 내역</span>
            <svg className={`${styles.sideChevron} ${historyOpen ? styles.sideChevronOpen : ''}`} width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M9 6l6 6-6 6" />
            </svg>
          </button>
          {historyOpen && (
            <div className={styles.sideHistory}>
              {/* 상담(세션) 하나당 한 줄. 추가 질문은 같은 상담 안의 대화라 따로 쌓지 않는다. */}
              {sessionRows.map((row) => {
                const isCurrent = row.id === currentId;
                return (
                  <div key={row.id} className={styles.sessionRow}>
                    <button
                      type="button"
                      className={`${styles.historyItem} ${isCurrent ? styles.historyItemOn : ''}`}
                      title={row.title}
                      aria-current={isCurrent ? 'true' : undefined}
                      // 답변이 나오는 중에는 다른 상담으로 넘어가지 못하게 한다(지금 답변이 저장되지 않는다).
                      disabled={!isCurrent && (streaming || pending)}
                      onClick={() => (isCurrent ? scrollToQuestion() : onOpenSession?.(row.id))}
                    >
                      {row.title}
                    </button>
                    {!isCurrent && onDeleteSession && (
                      <button
                        type="button"
                        className={styles.sessionDelete}
                        aria-label={`${row.title} 상담 기록 지우기`}
                        title="이 상담 기록 지우기"
                        onClick={() => onDeleteSession(row.id)}
                      >
                        ✕
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
        {onHelp && (
          <button type="button" className={`${styles.historyBtn} ${styles.sideHelp}`} aria-label="도움말" title="도움말" aria-haspopup="dialog" onClick={onHelp}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="8.5" />
              <path d="M9.6 9.5a2.5 2.5 0 1 1 3.6 2.3c-.8.4-1.2 1-1.2 1.9M12 16.8v.2" />
            </svg>
            <span className={styles.sideLabel}>도움말</span>
          </button>
        )}
      </div>

      <ConfirmDialog
        open={resetAsk}
        title="처음부터 다시 입력하시겠습니까?"
        description={'지금까지 입력한 정보와 이 상담 결과가 사라지고\n첫 질문 화면으로 돌아가요.'}
        confirmLabel="확인"
        cancelLabel="취소"
        onConfirm={() => {
          setResetAsk(false);
          onReset?.();
        }}
        onCancel={() => setResetAsk(false)}
      />

      {searchOpen && (
        <div className={styles.searchBar}>
          <input
            autoFocus
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') stepMatch(e.shiftKey ? -1 : 1);
              if (e.key === 'Escape') closeSearch();
            }}
            placeholder="대화에서 단어 찾기"
          />
          <span className={styles.searchCount}>{query.trim() ? `${matchCount ? matchIdx + 1 : 0}/${matchCount}` : ''}</span>
          <button type="button" aria-label="이전 결과" onClick={() => stepMatch(-1)} disabled={!matchCount}>
            ↑
          </button>
          <button type="button" aria-label="다음 결과" onClick={() => stepMatch(1)} disabled={!matchCount}>
            ↓
          </button>
          <button type="button" aria-label="검색 닫기" onClick={closeSearch}>
            ✕
          </button>
        </div>
      )}

      {inputOpen && (
        <div className={styles.inputMenu} data-input-menu>
          <SummaryPanel readOnly />
        </div>
      )}


      <div className={styles.log} ref={logRef} data-chat-log>
        {/* 채팅으로 바로 시작한 상담: 사용자가 처음 적은 문장을 맨 위에 보여준다 */}
        {answers.direct && answers.description && (
          <div className={styles.userRow}>
            <div className={styles.userMessage}>{answers.description}</div>
          </div>
        )}
        <div className={styles.aiMessage} data-answer={0}>
          {streaming && (
            <div className={styles.aiHead}>
              <span className={styles.streamingBadge}>{sections.length === 0 ? '생각 중…' : '답변 확인 중…'}</span>
            </div>
          )}

          <div className={styles.sections}>
            {sections.map((section, i) => {
              const isLast = i === sections.length - 1;
              const isAction = !!section.title && /해야|대응|조치/.test(section.title);
              return (
                <AiRow key={i} first={i === 0} avatar={mainAvatar} time={isLast && !streaming ? startedAt : undefined}>
                  {section.title && (
                    <div className={`${styles.msgTitle} ${isAction ? styles.msgTitleAction : ''}`}>
                      {section.title}
                    </div>
                  )}
                  {/* 첫 카드(당신의 경우): 입력한 사고 정보를 그림으로 먼저 보여준다 */}
                  {i === 0 && !answers.direct && <AccidentDiagram answers={answers} />}
                  <div className={styles.markdown}>
                    <ReactMarkdown components={mdComponents}>{section.body}</ReactMarkdown>
                    {streaming && isLast && <span className={styles.cursor} aria-hidden="true" />}
                  </div>
                  {/* 메신저처럼 말풍선 아래에 붙는 버튼 */}
                  {MESSENGER_STYLE && isLast && !streaming && firstCase && (
                    <button type="button" className={styles.bubbleAction} onClick={() => onCitationClick(firstCase)}>
                      관련 판례 보기
                    </button>
                  )}
                </AiRow>
              );
            })}
            {streaming && sections.length === 0 && <span className={styles.cursor} aria-hidden="true" />}
          </div>

        </div>

        {followUps.map((msg, mi) =>
          msg.role === 'user' ? (
            <div key={msg.id} data-msg-id={msg.id} className={styles.userRow}>
              <span className={styles.time}>{msg.time}</span>
              <div className={styles.userMessage}>{msg.text}</div>
            </div>
          ) : (
            <Fragment key={msg.id}>
              {splitFollowUp(msg.text).map((sec, si, arr) => {
                const isLastSec = si === arr.length - 1;
                return (
                  <AiRow
                    key={si}
                    first={si === 0}
                    avatar={msg.avatar ?? AI_AVATARS[0]}
                    time={isLastSec ? msg.time : undefined}
                    answer={answerNos.get(msg.id)}
                  >
                    {sec.title && <div className={styles.msgTitle}>{sec.title}</div>}
                    <div className={`${styles.markdown} ${styles.followMd}`}>
                      <FollowUpMarkdown
                        text={sec.body}
                        citations={msg.citations ?? NO_CITATIONS}
                        onClick={stableClick}
                        options={citeOptions}
                      />
                    </div>
                    {isLastSec && (
                      <>
                  {/* 가장 최근 답변에만: 더 알고 싶은 것을 눌러서 바로 물어볼 수 있다 */}
                  {msg.suggestions && msg.suggestions.length > 0 && mi === followUps.length - 1 && !pending && (
                    <div className={styles.suggest}>
                      <div className={styles.suggestLabel}>더 알고 싶은 게 있다면 눌러서 물어보세요</div>
                      <div className={styles.suggestRow}>
                        {msg.suggestions.map((q) => (
                          <button key={q} type="button" className={styles.suggestChip} onClick={() => void submitQuestion(q)}>
                            {q}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                      </>
                    )}
                  </AiRow>
                );
              })}
            </Fragment>
          ),
        )}
        {pending && <AiRow avatar={pendingAvatar}>판례를 찾아 답변을 만드는 중이에요…</AiRow>}
        {/* '이 답변이 도움이 되었나요?'는 추가 질문을 몇 번 주고받은 뒤에 한 번 묻는다 */}
        {!streaming && !pending && userQuestions.length >= RATING_AFTER_QUESTIONS && (
          <div className={styles.ratingWrap}>
            <RatingBar key={response.consultation_id} consultationId={response.consultation_id} />
          </div>
        )}
      </div>

      <form className={styles.inputRow} onSubmit={handleSend} data-coach="composer">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={streaming ? '답변이 끝나면 추가로 질문할 수 있어요' : '예) 과실비율은 어떻게 정해지나요?'}
          disabled={streaming || pending}
        />
        <button type="submit" aria-label="전송" disabled={streaming || pending}>
          ↑
        </button>
      </form>
      {/* 면책 안내: 답변 끝이 아니라 입력칸 아래에 항상 보여 준다 */}
      <p className={styles.footNote}>
        AI가 작성한 답변이라 실수가 있을 수 있어요.{' '}
        {response.disclaimer || '본 답변은 법률 자문이 아니며 참고용 안내예요. 정확한 판단을 위해서는 변호사 상담을 권장해요.'}
      </p>
    </div>
  );
}

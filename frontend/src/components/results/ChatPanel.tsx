import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { splitAnswer } from '../../lib/splitAnswer';
import SummaryPanel from '../wizard/SummaryPanel';
import RatingBar from './RatingBar';
import { makeCitationComponents } from './linkifyCitations';
import ReactMarkdown from 'react-markdown';
import type { Citation, ConsultationResponse } from '../../types/api';
import { ConsultationError, sendFollowUp, type FollowUpResponse } from '../../lib/api';
import { formatStatuteRef } from '../../lib/formatRefNo';
import { VerifyChip } from './VerifyBadge';
import styles from './ChatPanel.module.css';

interface ChatMessage {
  id: string;
  role: 'user' | 'ai';
  text: string;
  time: string;
  /** 후속 답변이 인용한 판례·법령 (검증 결과 포함) */
  citations?: Citation[];
  /** AI 답변마다 랜덤으로 고른 캐릭터 이미지 */
  avatar?: string;
}

interface ChatPanelProps {
  response: ConsultationResponse;
  onCitationClick: (citation: Citation) => void;
  /** 후속 질문의 인용 판례를 결과 화면(관련 판례 목록·서랍)에 합치도록 알린다. */
  onFollowUp?: (response: FollowUpResponse) => void;
  /** True while the answer is still streaming in — hides not-yet-final sections and locks the composer. */
  streaming?: boolean;
}

const AI_AVATARS = ['/characters/dragon1.png', '/characters/dragon2.png', '/characters/dragon3.png'];

function randomAvatar() {
  return AI_AVATARS[Math.floor(Math.random() * AI_AVATARS.length)];
}

function nowLabel() {
  return new Date().toLocaleTimeString('ko-KR', { hour: 'numeric', minute: '2-digit' });
}

/** KakaoTalk-style row: avatar + name only on the first bubble of a group, time beside the last one. */
function AiRow({
  first = true,
  avatar,
  time,
  children,
}: {
  first?: boolean;
  avatar: string;
  time?: string;
  children: ReactNode;
}) {
  return (
    <div className={styles.msg}>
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

export default function ChatPanel({ response, onCitationClick, onFollowUp, streaming = false }: ChatPanelProps) {
  const [followUps, setFollowUps] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState(false);
  const [startedAt] = useState(nowLabel);
  const [mainAvatar] = useState(randomAvatar);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [inputOpen, setInputOpen] = useState(false);
  const inputWrapRef = useRef<HTMLDivElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [matchIdx, setMatchIdx] = useState(0);
  const [matchCount, setMatchCount] = useState(0);
  const rangesRef = useRef<Range[]>([]);
  const [pendingAvatar, setPendingAvatar] = useState(AI_AVATARS[0]);
  const mdComponents = useMemo(
    () => makeCitationComponents(response.citations, onCitationClick, styles.inlineCite),
    [response.citations, onCitationClick],
  );
  const sections = useMemo(() => splitAnswer(response.answer), [response.answer]);
  const statuteCitations =response.citations.filter((c) => c.ref_type === 'statute');
  const caseCount = new Set(response.citations.filter((c) => c.ref_type === 'court_case').map((c) => c.ref_no)).size;

  const userQuestions = followUps.filter((m) => m.role === 'user');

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
    setHistoryOpen(false);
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

  const handleSend = async (e: FormEvent) => {
    e.preventDefault();
    const value = draft.trim();
    if (!value || pending) return;

    const userMsg: ChatMessage = { id: crypto.randomUUID(), role: 'user', text: value, time: nowLabel() };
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
        { id: crypto.randomUUID(), role: 'ai', text: reply.answer, time: nowLabel(), citations: reply.citations.filter((c) => c.verification !== 'not_found'), avatar },
      ]);
      onFollowUp?.(reply);
    } catch (err) {
      const message = err instanceof ConsultationError ? err.message : '답변을 가져오지 못했어요. 잠시 후 다시 시도해주세요.';
      setFollowUps((prev) => [...prev, { id: crypto.randomUUID(), role: 'ai', text: message, time: nowLabel(), avatar }]);
    } finally {
      setPending(false);
    }
  };

  return (
    <div className={styles.panel}>
      <div className={styles.panelHead}>
        <div>
          <h2>AI 법률 상담</h2>
          <div className={styles.count}>판례와 법령에 근거해 답변해요</div>
        </div>
        <div className={styles.headBtns}>
        <button
          type="button"
          className={styles.historyBtn}
          aria-label="대화 검색"
          aria-expanded={searchOpen}
          onClick={() => (searchOpen ? closeSearch() : (setSearchOpen(true), setHistoryOpen(false), setInputOpen(false)))}
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round">
            <circle cx="10.5" cy="10.5" r="6.5" />
            <path d="M15.5 15.5L21 21" />
          </svg>
        </button>
        <div ref={inputWrapRef} className={styles.inputWrap}>
          <button
            type="button"
            className={styles.historyBtn}
            aria-label="내가 입력한 정보 보기"
            aria-expanded={inputOpen}
            onClick={() => {
              setInputOpen((v) => !v);
              setSearchOpen(false);
              setHistoryOpen(false);
            }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#000" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="5" y="4" width="14" height="17" rx="2" />
              <path d="M9 4V3h6v1" />
              <path d="M9 10h6M9 14h6M9 18h3" />
            </svg>
          </button>
        </div>
        <button
          type="button"
          className={styles.historyBtn}
          aria-label="질문 히스토리"
          aria-expanded={historyOpen}
          onClick={() => {
            setHistoryOpen((v) => !v);
            setSearchOpen(false);
            setInputOpen(false);
          }}
        >
          <span />
          <span />
          <span />
        </button>
        </div>
      </div>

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

      {historyOpen && (
        <div className={styles.historyMenu}>
          <div className={styles.historyTitle}>질문 히스토리</div>
          <button type="button" className={styles.historyItem} onClick={() => scrollToQuestion()}>
            처음 상담 · AI 종합 분석
          </button>
          {userQuestions.map((q, i) => (
            <button key={q.id} type="button" className={styles.historyItem} onClick={() => scrollToQuestion(q.id)}>
              {i + 1}. {q.text}
            </button>
          ))}
          {userQuestions.length === 0 && <div className={styles.historyEmpty}>추가로 질문하면 여기에 쌓여요</div>}
        </div>
      )}

      <div className={styles.log} ref={logRef}>
        <div className={styles.aiMessage}>
          <div className={styles.aiHead}>
            <span className={styles.aiLabel}>AI 종합 분석</span>
            {streaming && (
              <span className={styles.streamingBadge}>{sections.length === 0 ? '생각 중…' : '답변 확인 중…'}</span>
            )}
          </div>

          {caseCount > 0 && (
            <p className={styles.caseIntro}>
              관련 판례 <strong>{caseCount}건</strong>을 찾아봤어요. 그중 입력하신 상황과 가장 비슷한 사건부터
              우선순위로 '관련 판례'에 담아두었어요.
            </p>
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
                  <div className={styles.markdown}>
                    <ReactMarkdown components={mdComponents}>{section.body}</ReactMarkdown>
                    {streaming && isLast && <span className={styles.cursor} aria-hidden="true" />}
                  </div>
                </AiRow>
              );
            })}
            {streaming && sections.length === 0 && <span className={styles.cursor} aria-hidden="true" />}
          </div>

          {!streaming && (
            <>
              {statuteCitations.length > 0 && (
                <div className={styles.citations}>
                  <div className={styles.citeLabel}>이 답변에서 인용한 법령 ({statuteCitations.length}건)</div>
                  <div className={styles.citeRow}>
                    {statuteCitations.map((citation) => (
                      <button
                        key={citation.ref_no + citation.char_offset}
                        type="button"
                        className={styles.citeBtn}
                        onClick={() => onCitationClick(citation)}
                      >
                        <VerifyChip citation={citation} label={formatStatuteRef(citation.ref_no)} />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <RatingBar key={response.consultation_id} consultationId={response.consultation_id} />

              <p className={styles.disclaimer}>{response.disclaimer}</p>
            </>
          )}
        </div>

        {followUps.map((msg) =>
          msg.role === 'user' ? (
            <div key={msg.id} data-msg-id={msg.id} className={styles.userRow}>
              <span className={styles.time}>{msg.time}</span>
              <div className={styles.userMessage}>{msg.text}</div>
            </div>
          ) : (
            <AiRow key={msg.id} avatar={msg.avatar ?? AI_AVATARS[0]} time={msg.time}>
              <div className={styles.markdown}>
                <ReactMarkdown
                  components={makeCitationComponents(msg.citations ?? [], onCitationClick, styles.inlineCite)}
                >
                  {msg.text}
                </ReactMarkdown>
              </div>
              {msg.citations && msg.citations.length > 0 && (
                <div className={styles.citations}>
                  <div className={styles.citeLabel}>이 답변에서 인용한 판례·법령 ({msg.citations.length}건)</div>
                  <div className={styles.citeRow}>
                    {msg.citations.map((citation) => (
                      <button
                        key={citation.ref_no + citation.char_offset}
                        type="button"
                        className={styles.citeBtn}
                        onClick={() => onCitationClick(citation)}
                      >
                        <VerifyChip
                          citation={citation}
                          label={citation.ref_type === 'statute' ? formatStatuteRef(citation.ref_no) : citation.ref_no}
                        />
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </AiRow>
          ),
        )}
        {pending && <AiRow avatar={pendingAvatar}>판례를 찾아 답변을 만드는 중이에요…</AiRow>}
      </div>

      <form className={styles.inputRow} onSubmit={handleSend}>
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
    </div>
  );
}

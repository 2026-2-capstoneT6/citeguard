import { useState, type FormEvent } from 'react';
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
  /** 후속 답변이 인용한 판례·법령 (검증 결과 포함) */
  citations?: Citation[];
}

interface ChatPanelProps {
  response: ConsultationResponse;
  onCitationClick: (citation: Citation) => void;
  /** 후속 질문의 인용 판례를 결과 화면(관련 판례 목록·서랍)에 합치도록 알린다. */
  onFollowUp?: (response: FollowUpResponse) => void;
  /** True while the answer is still streaming in — hides not-yet-final sections and locks the composer. */
  streaming?: boolean;
}

export default function ChatPanel({ response, onCitationClick, onFollowUp, streaming = false }: ChatPanelProps) {
  const [followUps, setFollowUps] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const [pending, setPending] = useState(false);
  const statuteCitations = response.citations.filter((c) => c.ref_type === 'statute');
  const caseCount = new Set(response.citations.filter((c) => c.ref_type === 'court_case').map((c) => c.ref_no)).size;

  const handleSend = async (e: FormEvent) => {
    e.preventDefault();
    const value = draft.trim();
    if (!value || pending) return;

    const userMsg: ChatMessage = { id: crypto.randomUUID(), role: 'user', text: value };
    const history = followUps.map((m) => ({ role: m.role, text: m.text }));
    setFollowUps((prev) => [...prev, userMsg]);
    setDraft('');
    setPending(true);

    try {
      const reply = await sendFollowUp(response.consultation_id, value, history);
      setFollowUps((prev) => [
        ...prev,
        { id: crypto.randomUUID(), role: 'ai', text: reply.answer, citations: reply.citations },
      ]);
      onFollowUp?.(reply);
    } catch (err) {
      const message = err instanceof ConsultationError ? err.message : '답변을 가져오지 못했어요. 잠시 후 다시 시도해주세요.';
      setFollowUps((prev) => [...prev, { id: crypto.randomUUID(), role: 'ai', text: message }]);
    } finally {
      setPending(false);
    }
  };

  return (
    <div className={styles.panel}>
      <div className={styles.panelHead}>
        <h2>AI 법률 상담</h2>
        <div className={styles.count}>판례와 법령에 근거해 답변해요</div>
      </div>

      <div className={styles.log}>
        <div className={styles.aiMessage}>
          <div className={styles.aiHead}>
            <span className={styles.aiLabel}>AI 종합 분석</span>
            {streaming && <span className={styles.streamingBadge}>답변 생성 중…</span>}
          </div>

          {caseCount > 0 && (
            <p className={styles.caseIntro}>
              관련 판례 <strong>{caseCount}건</strong>을 찾아봤어요. 그중 입력하신 상황과 가장 비슷한 사건부터
              우선순위로 '관련 판례'에 담아두었어요.
            </p>
          )}

          <div className={styles.markdown}>
            <ReactMarkdown>{response.answer}</ReactMarkdown>
            {streaming && <span className={styles.cursor} aria-hidden="true" />}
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

              <p className={styles.disclaimer}>{response.disclaimer}</p>
            </>
          )}
        </div>

        {followUps.map((msg) =>
          msg.role === 'user' ? (
            <div key={msg.id} className={styles.userMessage}>
              {msg.text}
            </div>
          ) : (
            <div key={msg.id} className={styles.aiShort}>
              <div className={styles.markdown}>
                <ReactMarkdown>{msg.text}</ReactMarkdown>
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
            </div>
          ),
        )}
        {pending && <div className={styles.aiShort}>판례를 찾아 답변을 만드는 중이에요…</div>}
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

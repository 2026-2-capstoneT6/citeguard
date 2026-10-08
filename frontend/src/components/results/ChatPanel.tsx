import { useState, type FormEvent } from 'react';
import ReactMarkdown from 'react-markdown';
import type { Citation, ConsultationResponse } from '../../types/api';
import { formatStatuteRef } from '../../lib/formatRefNo';
import { VerifyChip } from './VerifyBadge';
import styles from './ChatPanel.module.css';

interface ChatMessage {
  id: string;
  role: 'user' | 'ai';
  text: string;
}

interface ChatPanelProps {
  response: ConsultationResponse;
  onCitationClick: (citation: Citation) => void;
  /** True while the answer is still streaming in — hides not-yet-final sections and locks the composer. */
  streaming?: boolean;
}

export default function ChatPanel({ response, onCitationClick, streaming = false }: ChatPanelProps) {
  const [followUps, setFollowUps] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const statuteCitations = response.citations.filter((c) => c.ref_type === 'statute');
  const caseCount = new Set(response.citations.filter((c) => c.ref_type === 'court_case').map((c) => c.ref_no)).size;

  const handleSend = (e: FormEvent) => {
    e.preventDefault();
    const value = draft.trim();
    if (!value) return;

    const userMsg: ChatMessage = { id: crypto.randomUUID(), role: 'user', text: value };
    setFollowUps((prev) => [...prev, userMsg]);
    setDraft('');

    setTimeout(() => {
      const aiMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: 'ai',
        text: '질문을 확인했어요. 실제 서비스에서는 입력하신 상황과 관련 법률·판례를 바탕으로 답변을 드려요.',
      };
      setFollowUps((prev) => [...prev, aiMsg]);
    }, 500);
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

        {followUps.map((msg) => (
          <div key={msg.id} className={msg.role === 'user' ? styles.userMessage : styles.aiShort}>
            {msg.text}
          </div>
        ))}
      </div>

      <form className={styles.inputRow} onSubmit={handleSend}>
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={streaming ? '답변이 끝나면 추가로 질문할 수 있어요' : '예) 과실비율은 어떻게 정해지나요?'}
          disabled={streaming}
        />
        <button type="submit" aria-label="전송" disabled={streaming}>
          ↑
        </button>
      </form>
    </div>
  );
}

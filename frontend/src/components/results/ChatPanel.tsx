import { useState, type FormEvent } from 'react';
import type { Citation, ConsultationResponse } from '../../types/api';
import { flagLabel } from '../../lib/labels';
import { VerifyChip } from './VerifyBadge';
import TrustBadge from './TrustBadge';
import styles from './ChatPanel.module.css';

interface ChatMessage {
  id: string;
  role: 'user' | 'ai';
  text: string;
}

interface ChatPanelProps {
  response: ConsultationResponse;
  onCitationClick: (citation: Citation) => void;
}

export default function ChatPanel({ response, onCitationClick }: ChatPanelProps) {
  const [followUps, setFollowUps] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState('');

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
            <TrustBadge score={response.trust_score} band={response.trust_band} />
          </div>

          {response.answer.split('\n\n').map((paragraph, i) => (
            <p key={i} className={styles.paragraph}>
              {paragraph}
            </p>
          ))}

          {response.flags.length > 0 && (
            <ul className={styles.flags}>
              {response.flags.map((flag) => (
                <li key={flag}>⚠ {flagLabel[flag]}</li>
              ))}
            </ul>
          )}

          <div className={styles.citations}>
            <div className={styles.citeLabel}>이 답변에서 인용한 판례·법령 ({response.citations.length}건)</div>
            <div className={styles.citeRow}>
              {response.citations.map((citation) => (
                <button
                  key={citation.ref_no + citation.char_offset}
                  type="button"
                  className={styles.citeBtn}
                  onClick={() => onCitationClick(citation)}
                >
                  <VerifyChip citation={citation} label={citation.ref_no} />
                </button>
              ))}
            </div>
          </div>

          <p className={styles.disclaimer}>{response.disclaimer}</p>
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
          placeholder="예) 과실비율은 어떻게 정해지나요?"
        />
        <button type="submit" aria-label="전송">
          ↑
        </button>
      </form>
    </div>
  );
}

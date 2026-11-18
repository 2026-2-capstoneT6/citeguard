import styles from './QuestionCard.module.css';
import ownStyles from './DescriptionStep.module.css';

interface DescriptionStepProps {
  eyebrow: string;
  question: string;
  value: string;
  onChange: (value: string) => void;
}

export default function DescriptionStep({ eyebrow, question, value, onChange }: DescriptionStepProps) {
  return (
    <div className={styles.root}>
      <div className={styles.eyebrow}>{eyebrow}</div>
      <h2 className={styles.question}>{question}</h2>
      <textarea
        className={ownStyles.textarea}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="예) 직진 신호에 교차로를 지나는데 맞은편에서 좌회전하던 차와 부딪혔어요."
      />
      <div className={ownStyles.hint}>입력하신 내용은 관련 법률과 판례를 찾는 데 참고해요. 없으면 비워두고 넘어가도 돼요.</div>
    </div>
  );
}

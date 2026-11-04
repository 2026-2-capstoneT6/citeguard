import styles from './ReassuranceBanner.module.css';

const TILES = [
  {
    label: '걱정 마세요, 함께 해결해 드릴게요.',
    text: '사고 직후엔 누구나 혼란스럽고 당황하기 마련입니다. 지금은 복잡하게 생각하지 않으셔도 괜찮아요. 상황에 꼭 필요한 핵심 법률과 판례 정보부터 차근차근 함께 확인해 볼게요.',
  },
  {
    label: '필요한 정보를 한눈에 찾아보세요.',
    text: '왼쪽에는 입력해 주신 상황에 맞춘 답변이, 오른쪽에는 검증 절차를 거친 관련 판례가 정리되어 있습니다. 답변에 달린 태그를 클릭해 원문 근거까지 꼼꼼하게 확인해 보세요.',
  },
  {
    label: '서비스 이용 안내',
    text: '본 서비스가 제공하는 정보는 법적 판단을 돕기 위한 참고용 자료이며 법적 효력을 갖지 않습니다. 실제 소송, 합의, 보험 처리 등 중요한 결정을 내리시기 전에는 반드시 변호사 등 법률 전문가와 상담하시기 바랍니다.',
  },
];

export default function ReassuranceBanner() {
  return (
    <section className={styles.banner} aria-label="안내">
      {TILES.map((tile, i) => (
        <div key={tile.label} className={styles.tile}>
          <span className={styles.num}>{i + 1}</span>
          <div>
            <div className={styles.label}>{tile.label}</div>
            <p className={styles.text}>{tile.text}</p>
          </div>
        </div>
      ))}
    </section>
  );
}

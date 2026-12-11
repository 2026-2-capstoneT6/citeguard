// 결과 화면 도움말(코치마크) 단계. target 은 화면 요소의 data-coach 값이다.
// 대상 요소가 지금 화면에 없으면(예: 아직 인용이 없는 경우) 그 단계는 건너뛴다.
export interface CoachStep {
  target: string;
  title: string;
  text: string;
}

export const COACH_STEPS: CoachStep[] = [
  {
    target: 'input',
    title: '입력 정보',
    text: '상담을 위해 입력하신 사고 정보를\n확인할 수 있어요.',
  },
  {
    target: 'reset',
    title: '새로운 상담 시작',
    text: '사고 정보를 처음부터 다시 입력할\n 수 있어요.',
  },
  {
    target: 'search',
    title: '대화 검색',
    text: '답변과 대화 속에서 원하는 단어를\n검색해요.',
  },
  {
    target: 'history',
    title: '상담 내역',
    text: '지금 진행 중인 상담이 여기에 표시돼요.\n누르면 대화 맨 위로 이동해요.',
  },
  {
    target: 'composer',
    title: '추가 질문하기',
    text: '답변을 읽다가 궁금한 점이 생기면 여기에 바로 물어보세요.',
  },
  {
    target: 'chip',
    title: '판례 번호 칩',
    text: '답변 속 판례에 붙은 번호에 마우스를 올리면, 오른쪽에서 같은 번호의 판례가 강조돼요. 누르면 상세 내용을 볼 수 있어요.',
  },
  {
    target: 'cases',
    title: '관련 판례',
    text: '답변의 근거가 된 판례 목록이에요.\n카드를 누르면 판례 설명과 검증 결과를 함께 볼 수 있어요.',
  },
];

export const COACH_SEEN_KEY = 'results-coachmark-seen';

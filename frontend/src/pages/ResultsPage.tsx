import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import AppShell from '../components/layout/AppShell';
import ChatPanel from '../components/results/ChatPanel';
import CaseList from '../components/results/CaseList';
import CaseDrawer from '../components/results/CaseDrawer';
import Button from '../components/ui/Button';
import { useWizard } from '../context/WizardContext';
import { findCaseByNo } from '../data/cases';
import { findStatuteByKey } from '../data/statutes';
import type { Citation } from '../types/api';
import styles from './ResultsPage.module.css';

export default function ResultsPage() {
  const navigate = useNavigate();
  const { result, reset } = useWizard();
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);

  useEffect(() => {
    if (!result) {
      navigate('/', { replace: true });
    }
  }, [result, navigate]);

  if (!result) return null;

  const handleReset = () => {
    reset();
    navigate('/');
  };

  return (
    <AppShell variant="dark">
      <div className={styles.results}>
        <div className={styles.head}>
          <div>
            <h1>입력하신 상황에 맞는 법률 · 판례예요</h1>
            <p>정확한 판단을 위해 변호사 상담을 권장해요. 아래 내용은 참고용 안내예요.</p>
          </div>
          <Button variant="outline" onClick={handleReset}>
            처음부터 다시 입력하기
          </Button>
        </div>

        <div className={styles.grid}>
          <ChatPanel response={result} onCitationClick={setSelectedCitation} />
          <CaseList citations={result.citations} onSelect={setSelectedCitation} />
        </div>
      </div>

      <CaseDrawer
        citation={selectedCitation}
        caseDetail={
          selectedCitation?.ref_type === 'court_case' ? findCaseByNo(selectedCitation.ref_no) : undefined
        }
        statute={selectedCitation?.ref_type === 'statute' ? findStatuteByKey(selectedCitation.ref_no) : undefined}
        checkedAt={result.created_at}
        onClose={() => setSelectedCitation(null)}
      />
    </AppShell>
  );
}

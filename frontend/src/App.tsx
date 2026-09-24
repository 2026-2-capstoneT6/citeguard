import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { WizardProvider } from './context/WizardContext';
import LandingPage from './pages/LandingPage';
import WizardPage from './pages/WizardPage';
import LoadingPage from './pages/LoadingPage';
import ResultsPage from './pages/ResultsPage';

export default function App() {
  return (
    <BrowserRouter>
      <WizardProvider>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/wizard" element={<WizardPage />} />
          <Route path="/loading" element={<LoadingPage />} />
          <Route path="/results" element={<ResultsPage />} />
        </Routes>
      </WizardProvider>
    </BrowserRouter>
  );
}

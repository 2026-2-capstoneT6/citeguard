import type { ConsultationRequest } from '../types/api';
import { resolveStep, visibleSteps } from '../data/wizardSteps';
import type { WizardAnswers } from '../context/WizardContext';

export interface AnswerChip {
  key: keyof ConsultationRequest;
  eyebrow: string;
  text: string;
}

export function describeAnswers(answers: WizardAnswers): AnswerChip[] {
  const chips: AnswerChip[] = [];

  for (const step of visibleSteps(answers)) {
    const value = answers[step.key];
    if (value === undefined || value === '') continue;

    const shortLabel = step.eyebrow.split(' · ')[1] ?? step.eyebrow;

    if (step.type === 'choice') {
      const option = resolveStep(step, answers).options.find((o) => o.value === value);
      chips.push({ key: step.key, eyebrow: shortLabel, text: option?.label ?? String(value) });
    } else if (step.type === 'multi') {
      const picked = Array.isArray(value) ? value : [];
      if (picked.length === 0) continue;
      const labels = picked.map((v) => step.options?.find((o) => o.value === v)?.label ?? String(v));
      chips.push({ key: step.key, eyebrow: shortLabel, text: labels.join(', ') });
    } else if (step.type === 'yesno') {
      chips.push({ key: step.key, eyebrow: shortLabel, text: value ? '예' : '아니오' });
    } else {
      const text = String(value);
      chips.push({
        key: step.key,
        eyebrow: shortLabel,
        text: text.length > 24 ? `${text.slice(0, 24)}…` : text,
      });
    }
  }

  return chips;
}

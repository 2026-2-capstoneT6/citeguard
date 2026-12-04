// crypto.randomUUID 는 HTTPS/localhost 에서만 있다.
// 폰에서 http://<PC IP>:5173 으로 열면 없으므로 대체 값을 쓴다.
export const newId = (): string =>
  typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : `id-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

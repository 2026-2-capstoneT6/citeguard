// Statute ref_nos arrive as lookup keys without spacing (e.g. "도로교통법제25조제1항");
// insert spaces between the law name, article and paragraph for display.
export function formatStatuteRef(refNo: string): string {
  return refNo.replace(/^([가-힣]+?)(제\d+조.*)$/, '$1 $2').replace(/(조(?:의\d+)?)(제\d+항)/, '$1 $2');
}

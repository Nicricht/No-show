// Formato de pantalla chileno; la API conserva fechas ISO locales, sin conversiones de zona.
export function formatCL(value) {
  if (!value) return "";
  const m=String(value).match(/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$/);
  if (!m) return String(value);
  return m[3]+"/"+m[2]+"/"+m[1]+(m[4]!==undefined?" "+m[4]+":"+m[5]+(m[6]!==undefined?":"+m[6]:""):"");
}
export function parseCL(value, withTime=false) {
  const m=String(value).trim().match(withTime?/^(\d{2})\/(\d{2})\/(\d{4})\s+(\d{2}):(\d{2})(?::(\d{2}))?$/:/^(\d{2})\/(\d{2})\/(\d{4})$/);
  if(!m)throw Error(withTime?"Use DD/MM/AAAA HH:MM (24 horas).":"Use DD/MM/AAAA.");
  const [d,mo,y]=m.slice(1,4).map(Number);
  const leap=y%4===0&&(y%100!==0||y%400===0);
  const days=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];
  if(y<1||mo<1||mo>12||d<1||d>days[mo-1])throw Error("Fecha inválida.");
  if(withTime&&(Number(m[4])>23||Number(m[5])>59||Number(m[6]||0)>59))throw Error("Hora inválida.");
  return m[3]+"-"+m[2]+"-"+m[1]+(withTime?"T"+m[4]+":"+m[5]+":"+(m[6]||"00"):"");
}
export function formatDatesInText(value) {
  return String(value).replace(/\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b/g,formatCL);
}

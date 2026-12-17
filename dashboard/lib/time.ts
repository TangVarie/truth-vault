// 库里的时间 → 北京时间。看板 (/board)、座舱 (/console) 都用这一份, 和工作台的 bjTime 一个口径 (Asia/Shanghai)。
// PostgREST 回的 timestamptz 带 +00:00; 不带时区的 timestamp (如 snaps_last) 库里按 UTC 存 (dashboard_views_v7_pulse_desk.sql
// 的注释「按 UTC 读」), 直接 new Date 会按服务器本地时区解析, 所以先补 "Z"。"+08" 这种只写小时的偏移补成 "+08:00"。
const BJ_SHORT = new Intl.DateTimeFormat("en-CA", {
  timeZone: "Asia/Shanghai", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

const DB_TIME = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)(Z|[+-]\d{2}(?::?\d{2})?)?$/i;

export function parseDbTime(s: string | null | undefined): Date | null {
  const m = typeof s === "string" ? DB_TIME.exec(s.trim()) : null;
  if (!m) return null;
  let tz = (m[3] ?? "Z").toUpperCase();
  if (/^[+-]\d{2}$/.test(tz)) tz += ":00";
  else if (/^[+-]\d{4}$/.test(tz)) tz = `${tz.slice(0, 3)}:${tz.slice(3)}`;
  const d = new Date(`${m[1]}T${m[2]}${tz}`);
  return Number.isNaN(d.getTime()) ? null : d;
}

/** 北京时间 "MM-DD HH:mm"; 空的、读不出来的回 "—"。 */
export function bjShort(s: string | null | undefined): string {
  const d = parseDbTime(s);
  if (!d) return "—";
  const parts = BJ_SHORT.formatToParts(d);
  const v = (k: string) => parts.find((x) => x.type === k)?.value ?? "";
  return `${v("month")}-${v("day")} ${v("hour")}:${v("minute")}`;
}

/** last 到 now 隔了几小时 (now 读不出来就按此刻); last 读不出来回 null。 */
export function ageHours(last: string | null | undefined, now?: string | null): number | null {
  const a = parseDbTime(last);
  if (!a) return null;
  const b = parseDbTime(now)?.getTime() ?? Date.now();
  return (b - a.getTime()) / 3_600_000;
}

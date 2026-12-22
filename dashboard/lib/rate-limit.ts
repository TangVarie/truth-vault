/**
 * 收口令的两个路由 (团队登录、工作台解锁) 的限次: 同一来源 5 分钟内错 10 次就先等, 对的口令也不放; 输对一次清零。
 *
 * 次数记在函数实例的内存里: 每个实例各记各的、冷启动清零, 只挡单机连着猜; 要跨实例得在 Vercel Firewall 加规则。
 * 同一个出口 IP 的人共用一份次数: 有人连错, 他停手后同事最多等 5 分钟 (挡着的时候不再记, 不会越等越久); 已经登录的人不受影响。
 */
export const MAX_FAILURES = 10;
export const WINDOW_MS = 5 * 60_000;
export const MAX_KEYS = 4096;

const attempts = new Map<string, number[]>();

/** 来源 IP: 只认 Vercel 自己写的头 (外来的同名头会被它盖掉)。x-forwarded-for 不看, 别的环境里可以伪造。本机没有这两个头, 都算一个来源。 */
export function clientKey(headers: Headers): string {
  return headers.get("x-vercel-forwarded-for") || headers.get("x-real-ip") || "unknown";
}

/**
 * 比口令之前调。返回还要等几秒; 0 = 可以试。
 * 可以试时先按错的记上一次, 输对了再 clearAttempts —— 比口令是异步的, 比完才记的话同时发来的一批都能过。
 */
export function takeAttempt(key: string, now = Date.now()): number {
  const recent = (attempts.get(key) ?? []).filter((t) => now - t < WINDOW_MS);
  if (recent.length >= MAX_FAILURES) return Math.ceil((recent[0] + WINDOW_MS - now) / 1000);
  attempts.delete(key); // 重新放到最后, 满了先丢最久没动的
  if (attempts.size >= MAX_KEYS) attempts.delete(attempts.keys().next().value!);
  attempts.set(key, [...recent, now]);
  return 0;
}

export function clearAttempts(key: string): void {
  attempts.delete(key);
}

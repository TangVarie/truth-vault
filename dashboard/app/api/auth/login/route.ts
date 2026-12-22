import { NextResponse } from "next/server";
import { checkPassword, createSessionToken, SESSION_COOKIE, SESSION_MAX_AGE } from "@/lib/auth";
import { clearAttempts, clientKey, takeAttempt } from "@/lib/rate-limit";
import { sameOriginNext, sanitizeNext } from "@/lib/safe-next";

export async function POST(req: Request) {
  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return NextResponse.json({ error: "Invalid form data" }, { status: 400 });
  }
  const pw = String(form.get("password") || "");
  const next = sanitizeNext(String(form.get("next") || "/console"));

  const key = `login:${clientKey(req.headers)}`;
  const wait = takeAttempt(key);
  if (wait > 0) {
    const res = NextResponse.redirect(new URL(`/login?error=wait&next=${encodeURIComponent(next)}`, req.url), 303);
    res.headers.set("Retry-After", String(wait));
    return res;
  }
  if (!(await checkPassword(pw))) {
    return NextResponse.redirect(new URL(`/login?error=1&next=${encodeURIComponent(next)}`, req.url), 303);
  }
  clearAttempts(key);

  const res = NextResponse.redirect(sameOriginNext(next, req.url), 303);
  res.cookies.set(SESSION_COOKIE, await createSessionToken(), {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: SESSION_MAX_AGE,
  });
  return res;
}

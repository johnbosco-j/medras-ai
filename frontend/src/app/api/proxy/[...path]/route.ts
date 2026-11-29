import { NextRequest, NextResponse } from "next/server";

const MAX_BODY = 10 * 1024 * 1024 + 64 * 1024;
const NO_STORE = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
const COOKIE_NAME = "medras_session";

function fail(status: number, detail: string) {
  return NextResponse.json({ detail }, { status, headers: NO_STORE });
}

async function handleProxy(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  if (path.some((segment) => !/^[A-Za-z0-9_.-]+$/.test(segment) || segment === "." || segment === "..")) {
    return fail(400, "Invalid API path.");
  }
  const backend = process.env.BACKEND_INTERNAL_URL
    || (process.env.VERCEL ? undefined : "http://127.0.0.1:8000");
  if (!backend) return fail(503, "Backend endpoint is not configured.");
  let base: URL;
  try {
    base = new URL(backend);
    if (base.username || base.password || !["https:", "http:"].includes(base.protocol)
        || (process.env.VERCEL && base.protocol !== "https:")) throw new Error("invalid endpoint");
  } catch {
    return fail(503, "Backend endpoint is not configured for this deployment.");
  }

  const mutating = !["GET", "HEAD"].includes(req.method);
  const origin = req.headers.get("origin");
  const expectedOrigin = process.env.MEDRAS_PUBLIC_ORIGIN || req.nextUrl.origin;
  if (mutating && ((origin && origin !== expectedOrigin)
      || req.headers.get("sec-fetch-site") === "cross-site")) {
    return fail(403, "Cross-origin mutation is not permitted.");
  }
  const headers = new Headers();
  for (const name of ["x-profile-id", "authorization", "content-type", "origin", "sec-fetch-site"]) {
    const value = req.headers.get(name);
    if (value) headers.set(name, value);
  }
  const session = req.cookies.get(COOKIE_NAME);
  if (session) headers.set("cookie", `${COOKIE_NAME}=${session.value}`);

  try {
    let body: Uint8Array<ArrayBuffer> | undefined;
    if (mutating && req.body) {
      const size = req.headers.get("content-length");
      if (size && (!/^\d+$/.test(size) || Number(size) > MAX_BODY)) {
        return fail(413, "Request exceeds the upload limit.");
      }
      const reader = req.body.getReader();
      const chunks: Uint8Array[] = [];
      let length = 0;
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        length += value.byteLength;
        if (length > MAX_BODY) {
          await reader.cancel();
          return fail(413, "Request exceeds the upload limit.");
        }
        chunks.push(value);
      }
      body = new Uint8Array(length);
      let offset = 0;
      for (const chunk of chunks) {
        body.set(chunk, offset);
        offset += chunk.byteLength;
      }
    }
    const upstream = new URL(base.origin);
    upstream.pathname = base.pathname.replace(/\/$/, "") + "/" + path.join("/");
    upstream.search = req.nextUrl.search;
    const res = await fetch(upstream, {
      method: req.method, headers, body, cache: "no-store", redirect: "manual",
      signal: AbortSignal.timeout(45_000),
    });
    const out = new Headers(NO_STORE);
    for (const name of ["content-type", "content-disposition", "retry-after", "x-speech-provider", "x-speech-model"]) {
      const value = res.headers.get(name);
      if (value) out.set(name, value);
    }
    if (path.join("/") === "auth/session") {
      const cookie = res.headers.get("set-cookie");
      if (cookie?.startsWith(`${COOKIE_NAME}=`)) out.append("set-cookie", cookie);
    }
    return new NextResponse(res.body, { status: res.status, headers: out });
  } catch {
    return fail(502, "Backend service unreachable from frontend proxy.");
  }
}

export const GET = handleProxy;
export const POST = handleProxy;
export const PUT = handleProxy;
export const PATCH = handleProxy;
export const DELETE = handleProxy;

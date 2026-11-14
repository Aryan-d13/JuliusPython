import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { jwtVerify } from "jose";

const JWT_SECRET_STRING =
  process.env.JULIUS_JWT_SECRET_KEY ||
  process.env.NEXT_PUBLIC_JWT_SECRET_KEY ||
  "julius-development-secret-key-change-in-production-min-32-bytes";

const JWT_SECRET = new TextEncoder().encode(JWT_SECRET_STRING);

async function verifySessionToken(token?: string | null): Promise<boolean> {
  if (!token) return false;
  try {
    const { payload } = await jwtVerify(token, JWT_SECRET, {
      algorithms: ["HS256"],
    });
    return Boolean(payload && payload.sub);
  } catch {
    return false;
  }
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // 0. Static assets and files with extensions bypass middleware completely
  if (
    pathname.includes(".") ||
    pathname.startsWith("/_next") ||
    pathname.startsWith("/api")
  ) {
    return NextResponse.next();
  }

  const sessionCookie = request.cookies.get("julius_session");
  const isAuthenticated = await verifySessionToken(sessionCookie?.value);

  // 1. Explicitly allowlisted public paths (Default-Deny architecture)
  const isPublicRoute =
    pathname === "/" ||
    pathname === "/signin" ||
    pathname.startsWith("/auth") ||
    pathname.startsWith("/api/auth");

  // 2. If authenticated and accessing landing page or signin, redirect to primary workspace (/create-job)
  if (isAuthenticated && (pathname === "/" || pathname === "/signin")) {
    return NextResponse.redirect(new URL("/create-job", request.url));
  }

  // 3. Default-Deny: If unauthenticated and accessing ANY non-public route, redirect to home with redirect param
  if (!isAuthenticated && !isPublicRoute) {
    const loginUrl = new URL("/", request.url);
    loginUrl.searchParams.set("redirect", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    /*
     * Match all request paths except for:
     * - api routes
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - static files with extensions (e.g. .png, .jpg, .svg, .ico, .json, etc.)
     */
    "/((?!api|_next/static|_next/image|.*\\.[\\w]+$).*)",
  ],
};

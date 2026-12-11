export function resolveRoute(pathname, session, features = [], area) {
  const path = pathname.toLowerCase().replace(/\/+$/, "") || "/";
  const privatePath = area === "private" || path === "/app" || path.startsWith("/app/");
  if (session.status === "loading" || session.status === "error") return session.status;
  if (privatePath && session.status !== "authenticated") return "/login";
  if ((area === "public" || ["/", "/login", "/register"].includes(path)) && session.status === "authenticated") return "/app";
  if (path === "/app/admin" && features.includes("admin") && session.user?.role !== "admin") return "forbidden";
  return "allow";
}

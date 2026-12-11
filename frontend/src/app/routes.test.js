import { describe, expect, it } from "vitest";
import { resolveRoute } from "./routes.jsx";

const guest = { status: "guest", user: null };
const athlete = { status: "authenticated", user: { role: "user" } };
describe("UT-20 · маршруты", () => {
  it("отправляет гостя на вход со всех личных адресов", () => {
    for (const path of ["/app", "/app/profile", "/app/workouts/new", "/app/workouts"]) {
      expect(resolveRoute(path, guest)).toBe("/login");
    }
  });
  it("открывает главную для вошедшего пользователя", () => {
    for (const path of ["/", "/login", "/register", "/login/"]) expect(resolveRoute(path, athlete)).toBe("/app");
    expect(resolveRoute("/app/profile", athlete)).toBe("allow");
  });
  it("учитывает роль и состояние проверки", () => {
    expect(resolveRoute("/app/admin", athlete, ["admin"])).toBe("forbidden");
    expect(resolveRoute("/app/profile", { status: "loading" })).toBe("loading");
    expect(resolveRoute("/app/profile", { status: "error" })).toBe("error");
  });
});

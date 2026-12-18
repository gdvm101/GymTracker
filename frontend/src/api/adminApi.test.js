import { afterEach, expect, it, vi } from "vitest";
import { createExercise, listUsers, setUserStatus, updateExercise } from "./adminApi.js";
import { listExercises } from "./exercisesApi.js";

const user = { id: 12, email: "athlete@example.test", role: "user", is_blocked: false };
const admin = { id: 8, email: "coach@example.test", role: "admin", is_blocked: false };
const exercise = { id: 100, name: "Подъём на носки", description: null, load_type: "external" };

afterEach(() => vi.unstubAllGlobals());

it("R35 получает аккаунты в порядке сервера и допускает пустой список", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([admin, user])).mockResolvedValueOnce(Response.json([]));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await listUsers(signal)).toEqual([admin, user]);
  expect(fetch.mock.calls[0][0]).toBe("/api/v1/admin/users");
  expect(fetch.mock.calls[0][1]).toMatchObject({ method: "GET", signal, credentials: "same-origin" });
  expect(await listUsers()).toEqual([]);
});

it("R35 отклоняет неоднозначный список и неполные записи", async () => {
  for (const data of [null, {}, [user, user], [{ ...user, role: "owner" }], [{ ...user, id: -1 }],
    [{ ...user, email: "" }], [{ ...user, is_blocked: "false" }]]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data)));
    await expect(listUsers()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("R36 передаёт желаемый статус и заголовок CSRF", async () => {
  for (const blocked of [true, false]) {
    const updated = { ...user, is_blocked: blocked };
    const fetch = vi.fn().mockResolvedValue(Response.json(updated));
    vi.stubGlobal("fetch", fetch);
    expect(await setUserStatus(12, blocked, "token")).toEqual(updated);
    const [url, options] = fetch.mock.calls[0];
    expect(url).toBe("/api/v1/admin/users/12/status");
    expect(options.method).toBe("PATCH");
    expect(options.headers["X-CSRF-Token"]).toBe("token");
    expect(JSON.parse(options.body)).toEqual({ is_blocked: blocked });
  }
});

it("R36 сверяет идентификатор аккаунта и запрошенный статус", async () => {
  for (const data of [null, user, { ...admin, is_blocked: true }]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data)));
    await expect(setUserStatus(user.id, true, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("R08 проверяет структуру записей и однозначность идентификаторов", async () => {
  for (const items of [[], [exercise, { ...exercise, id: 101, load_type: "bodyweight" }]]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ items })));
    expect(await listExercises()).toEqual({ items });
  }
  for (const items of [null, [null], [exercise, exercise], [{ ...exercise, name: " " }],
    [{ ...exercise, description: 5 }], [{ ...exercise, load_type: "kg" }]]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ items })));
    await expect(listExercises()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("R37 передаёт поля упражнения и токен, принимает присвоенный сервером id", async () => {
  const fields = { name: exercise.name, load_type: "external" };
  const fetch = vi.fn().mockResolvedValue(Response.json(exercise, { status: 201 }));
  vi.stubGlobal("fetch", fetch);
  expect(await createExercise(fields, "token")).toEqual(exercise);
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe("/api/v1/admin/exercises");
  expect(options.method).toBe("POST");
  expect(options.headers["X-CSRF-Token"]).toBe("token");
  expect(JSON.parse(options.body)).toEqual(fields);
});

it("R38 отправляет только изменённые поля, в том числе явную очистку описания", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json(exercise));
  vi.stubGlobal("fetch", fetch);
  expect(await updateExercise(100, { description: null }, "token")).toEqual(exercise);
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe("/api/v1/admin/exercises/100");
  expect(options.method).toBe("PATCH");
  expect(options.headers["X-CSRF-Token"]).toBe("token");
  expect(JSON.parse(options.body)).toEqual({ description: null });
});

it("R37 и R38 отклоняют ошибочное подтверждение записи", async () => {
  for (const data of [null, { ...exercise, id: 0 }, { ...exercise, name: "Жим" }]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data)));
    await expect(createExercise({ name: exercise.name }, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
  for (const data of [null, { ...exercise, id: 101 }, { ...exercise, description: "Прежний текст" }]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data)));
    await expect(updateExercise(100, { description: null }, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

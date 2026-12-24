import { afterEach, expect, it, vi } from "vitest";
import { createGroup, getRanking, joinGroup, leaveGroup, listGroups, listMembers } from "./groupsApi.js";

const group = { id: 8, name: "Секция", joined: true };
const person = { id: 2, name: "Анна" };
const score = { place: 1, user: person, workout_count: 0 };

afterEach(() => vi.unstubAllGlobals());

it("R39 и R43 передают сигнал отмены и получают открытые названия и имена", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json([group])).mockResolvedValueOnce(Response.json([person]));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await listGroups(signal)).toEqual([group]);
  expect(await listMembers(8, signal)).toEqual([person]);
  expect(fetch.mock.calls.map(([url, opts]) => [url, opts.signal])).toEqual([
    ["/api/v1/groups", signal], ["/api/v1/groups/8/members", signal],
  ]);
});

it("R40–R42 отправляют CSRF, имя для создания и пустое тело для изменения членства", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json(group, { status: 201 }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetch);
  expect(await createGroup("  Секция ", "token")).toEqual(group);
  await joinGroup(8, "token");
  await leaveGroup(8, "token");
  expect(fetch.mock.calls.map(([url, opts]) => [url, opts.method, opts.body, opts.headers["X-CSRF-Token"]]))
    .toEqual([
      ["/api/v1/groups", "POST", '{"name":"Секция"}', "token"],
      ["/api/v1/groups/8/membership", "POST", undefined, "token"],
      ["/api/v1/groups/8/membership", "DELETE", undefined, "token"],
    ]);
});

it("R44 запрашивает текущую неделю без границ и сохраняет односторонний диапазон", async () => {
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(Response.json([score])));
  vi.stubGlobal("fetch", fetch);
  expect(await getRanking(8, {})).toEqual([score]);
  await getRanking(8, { date_from: "", date_to: "2026-10-10" });
  await getRanking(8, { date_from: "2026-10-01", date_to: "2026-10-09" });
  expect(fetch.mock.calls.map(([url]) => url)).toEqual([
    "/api/v1/groups/8/ranking",
    "/api/v1/groups/8/ranking?date_to=2026-10-10",
    "/api/v1/groups/8/ranking?date_from=2026-10-01&date_to=2026-10-09",
  ]);
});

it("отклоняет искажённые ответы о членстве, составе и местах", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json([{ ...group, joined: "true" }]))
    .mockResolvedValueOnce(Response.json({ ...group, joined: false }, { status: 201 }))
    .mockResolvedValueOnce(Response.json([{ id: 1 }]))
    .mockResolvedValueOnce(Response.json([{ ...score, workout_count: -1 }]))
    .mockResolvedValueOnce(Response.json([score, { ...score, place: 3 }]));
  vi.stubGlobal("fetch", fetch);
  for (const load of [listGroups, () => createGroup("Секция"), () => listMembers(8),
    () => getRanking(8), () => getRanking(8)]) {
    await expect(load()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

import { afterEach, expect, it, vi } from "vitest";
import { decideRequest, getFriendProfile, listFriends, listRequests, removeFriend, searchUsers, sendRequest } from "./socialApi.js";

const anna = { id: 2, name: "Анна" };
const boris = { id: 14, name: "Борис" };
const invite = { id: 5, sender: anna, recipient_id: boris.id, status: "pending" };

afterEach(() => vi.unstubAllGlobals());

it("R28 кодирует часть имени и отмечает только ожидающие исходящие запросы", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json([anna, boris], { headers: { "X-Pending-Recipients": "12,14" } }))
    .mockResolvedValueOnce(Response.json([boris]));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await searchUsers("  А&Б_%  ", signal)).toEqual([{ ...anna, pending: false }, { ...boris, pending: true }]);
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe("/api/v1/users/search?q=%D0%90%26%D0%91_%25");
  expect(options.signal).toBe(signal);
  expect(await searchUsers("Борис")).toEqual([{ ...boris, pending: false }]);
});

it("R29, R30 и R34 отклоняют ошибочные данные и карточку другого человека", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json([{ id: -1, name: "Анна" }]))
    .mockResolvedValueOnce(Response.json([{ ...invite, status: "accepted" }]))
    .mockResolvedValueOnce(Response.json(boris));
  vi.stubGlobal("fetch", fetch);
  for (const load of [listFriends, listRequests, () => getFriendProfile(anna.id)]) {
    await expect(load()).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

it("R31–R33 различают получателя, номер запроса и друга и передают CSRF", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json(invite, { status: 201 }))
    .mockResolvedValueOnce(Response.json({ ...invite, status: "accepted" }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal("fetch", fetch);
  await sendRequest(boris.id, "token");
  await decideRequest(invite.id, "accept", "token");
  await removeFriend(anna.id, "token");
  expect(fetch.mock.calls.map(([url, opts]) => [url, opts.method, opts.body, opts.headers["X-CSRF-Token"]]))
    .toEqual([
      ["/api/v1/friends/requests", "POST", '{"recipient_id":14}', "token"],
      ["/api/v1/friends/requests/5", "PATCH", '{"action":"accept"}', "token"],
      ["/api/v1/friends/2", "DELETE", undefined, "token"],
    ]);
});

it("не подтверждает отправку или решение по чужой заявке", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(Response.json({ ...invite, recipient_id: 7 }, { status: 201 }))
    .mockResolvedValueOnce(Response.json({ ...invite, id: 6, status: "rejected" }));
  vi.stubGlobal("fetch", fetch);
  await expect(sendRequest(14, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(decideRequest(5, "reject", "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  expect(fetch).toHaveBeenCalledTimes(2);
});

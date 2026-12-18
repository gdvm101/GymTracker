import { afterEach, expect, it, vi } from "vitest";
import { getExercise, listExercises } from "./exercisesApi.js";

const press = { id: 10, name: "Жим гантелей", description: null, load_type: "external" };

afterEach(() => vi.unstubAllGlobals());

it("R08 запрашивает полный список без параметров при очистке", async () => {
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(Response.json({ items: [press] })));
  vi.stubGlobal("fetch", fetch);
  for (const search of [undefined, "", "  "]) {
    expect(await listExercises(undefined, search)).toEqual({ items: [press] });
    expect(fetch.mock.lastCall[0]).toBe("/api/v1/exercises");
  }
});

it("R08 кодирует подстроку одним параметром и передаёт сигнал отмены", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ items: [] }));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  const term = "жИм & 50%_A/B + #1";
  expect(await listExercises(signal, "  " + term + "  ")).toEqual({ items: [] });
  const [path, options] = fetch.mock.calls[0];
  const url = new URL(path, "http://localhost");
  expect(url.pathname).toBe("/api/v1/exercises");
  expect([...url.searchParams]).toEqual([["search", term]]);
  expect(options).toMatchObject({ method: "GET", signal, credentials: "same-origin" });
});

it("R09 запрашивает выбранное упражнение по id в текущем сеансе", async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json(press));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await getExercise(10, signal)).toEqual(press);
  const [url, options] = fetch.mock.calls[0];
  expect(url).toBe("/api/v1/exercises/10");
  expect(options).toMatchObject({ method: "GET", signal, credentials: "same-origin" });
});

it("R09 отклоняет другую карточку и повреждённые данные", async () => {
  for (const data of [null, { items: [press] }, { ...press, id: 11 }, { ...press, load_type: "unknown" }]) {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json(data)));
    await expect(getExercise(10)).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

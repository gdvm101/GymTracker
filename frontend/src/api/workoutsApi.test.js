import { afterEach, expect, it, vi } from "vitest";
import { saveWorkout } from "./workoutsApi.js";

afterEach(() => vi.unstubAllGlobals());

it("определяет успешный ответ без ID как неподтверждённое сохранение", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response(null, { status: 204 }))
    .mockResolvedValueOnce(Response.json({}))
    .mockResolvedValueOnce(Response.json({ id: 14 }, { status: 201 }));
  vi.stubGlobal("fetch", fetch);
  await expect(saveWorkout({}, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(saveWorkout({}, "token")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  await expect(saveWorkout({}, "token")).resolves.toMatchObject({ id: 14 });
  expect(fetch).toHaveBeenCalledTimes(3);
});

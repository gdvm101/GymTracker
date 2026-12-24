import { afterEach, expect, it, vi } from "vitest";
import { getAnswer } from "./aiApi.js";

afterEach(() => vi.unstubAllGlobals());

it("R45 отправляет вопрос с CSRF и передаёт сигнал отмены", async () => {
  const question = { mode: "text", text: "С чего начать?" };
  const fetch = vi.fn().mockResolvedValue(Response.json({ mode: "text", text: " Ответ " }));
  vi.stubGlobal("fetch", fetch);
  const { signal } = new AbortController();
  expect(await getAnswer(question, "csrf", signal)).toBe("Ответ");
  expect(fetch).toHaveBeenCalledWith("/api/v1/ai/answer", expect.objectContaining({
    method: "POST", body: JSON.stringify(question), signal, credentials: "same-origin",
    headers: expect.objectContaining({ "X-CSRF-Token": "csrf" }),
  }));
});

it("отклоняет ответ другого режима и пустой текст", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json({ mode: "text", text: "Недавний ответ" }))
    .mockResolvedValueOnce(Response.json({ mode: "history", text: "  " }));
  vi.stubGlobal("fetch", fetch);
  for (let i = 0; i < 2; i++) {
    await expect(getAnswer({ mode: "history" }, "csrf")).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  }
});

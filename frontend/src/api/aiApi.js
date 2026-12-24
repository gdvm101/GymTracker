import { ApiError, request } from "./httpClient.js";

export async function getAnswer(question, csrfToken, signal) {
  const answer = await request("POST", "/ai/answer", { json: question, csrfToken, signal });
  if (answer?.mode !== question.mode || typeof answer.text !== "string" || !answer.text.trim()) {
    throw new ApiError(200, "INVALID_RESPONSE", "Не удалось получить ответ помощника. Повторите запрос.");
  }
  return answer.text.trim();
}

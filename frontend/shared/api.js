export class ApiError extends Error {
  constructor(message, status = 0, code = "NETWORK_ERROR") { super(message); this.status = status; this.code = code; }
}
let csrf = "";
export function setCsrf(value) { csrf = value || ""; }
export async function api(path, {method = "GET", body, signal} = {}) {
  const headers = {"Accept": "application/json"};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (!["GET", "HEAD"].includes(method) && csrf) headers["X-CSRF-Token"] = csrf;
  let response;
  try { response = await fetch(`/api${path}`, {method, credentials: "same-origin", headers, body: body === undefined ? undefined : JSON.stringify(body), signal}); }
  catch (error) { if (error.name === "AbortError") throw error; throw new ApiError("网络连接失败，请检查连接后重试"); }
  if (response.status === 204) return null;
  let value;
  try { value = await response.json(); } catch { throw new ApiError("服务返回异常，请稍后重试", response.status, "INVALID_RESPONSE"); }
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new CustomEvent("session-expired"));
    throw new ApiError(value.error?.message || "操作失败，请重试", response.status, value.error?.code);
  }
  return value;
}

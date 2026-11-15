export async function api<T>(
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const response = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    body: body === undefined ? undefined : JSON.stringify(body),
    headers:
      body === undefined ? undefined : { "Content-Type": "application/json" },
    signal,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "请求未完成");
  return data;
}
export const time = (value: string) =>
  value ? new Date(value).toISOString().slice(0, 16).replace("T", " ") : "—";
export const number = (value: unknown) =>
  typeof value === "number"
    ? value.toLocaleString("zh-CN", { maximumFractionDigits: 2 })
    : "—";
export const toolNames: Record<string, string> = {
  inspect_documents: "人工核对的图片资料",
  inspect_event_trend: "整段趋势与邻站",
  inspect_event: "事件范围",
  inspect_observation: "观测与规则",
  inspect_time_window: "时间变化",
  inspect_neighbors: "邻站对照",
  search_methods: "方法检索",
};
export function download(value: unknown, name: string) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

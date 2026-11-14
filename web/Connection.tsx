import { useRef, useState, useEffect } from "react";
import { X } from "lucide-react";
import { api } from "./api";
import type { Status } from "./types";
export default function Connection({
  status,
  onClose,
  onChanged,
}: {
  status: Status;
  onClose: () => void;
  onChanged: () => Promise<void>;
}) {
  const [key, setKey] = useState(""),
    [model, setModel] = useState(status.ai_model),
    [remember, setRemember] = useState(true),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api("ai-config", { api_key: key, model, remember });
      await onChanged();
      onClose();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <dialog ref={ref} onCancel={onClose} className="connection-dialog">
      <button
        className="dialog-close"
        aria-label="关闭连接设置"
        onClick={onClose}
      >
        <X size={18} />
      </button>
      <span className="eyebrow">模型连接</span>
      <h2>连接 DeepSeek</h2>
      <p className="muted">
        {status.ai_configured
          ? "连接已配置，密钥留空可保留。"
          : "输入本机密钥后，才能发起真实调查。"}
        保存设置不会调用模型。
      </p>
      <form onSubmit={save}>
        <label>
          API 密钥
          <input
            type="password"
            autoComplete="off"
            value={key}
            onChange={(e) => setKey(e.target.value)}
            placeholder={
              status.ai_configured ? "已配置，不回显" : "仅保存在本机"
            }
          />
        </label>
        <label>
          模型名称
          <input
            required
            value={model}
            onChange={(e) => setModel(e.target.value)}
          />
        </label>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={remember}
            onChange={(e) => setRemember(e.target.checked)}
          />
          记住本机连接（Windows 加密）
        </label>
        <small>
          密钥不进入代码、报告或浏览器存储。新副本与旧工程连接设置独立。
        </small>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button className="primary full" disabled={busy}>
          {busy ? "保存中…" : "保存连接"}
        </button>
      </form>
      {status.remembered && (
        <button
          className="text-button"
          onClick={async () => {
            try {
              await api("forget-connection", {});
              await onChanged();
              onClose();
            } catch (e) {
              setError((e as Error).message);
            }
          }}
        >
          清除本机已保存连接
        </button>
      )}
    </dialog>
  );
}

import { ZoomIn, ZoomOut, RotateCw, Maximize2 } from "lucide-react";
import { useEffect, useState } from "react";
import { api, time } from "./api";

export type Anchor = { field: string; quote: string; box: [number, number, number, number] };
type Alignment = {
  station: "same" | "check" | "unknown";
  time: "inside" | "outside" | "unknown" | "date";
  context_only: boolean;
  station_name: string;
  start: string;
  end: string;
};
const stationText = { same: "站名一致", check: "站名需核对", unknown: "站名不明确" };
const timeText = {
  inside: "记录在事件内",
  outside: "记录在事件外",
  date: "仅日期重合",
  unknown: "日期或时区不明确",
};
export function ImageCrosscheck({
  eventId,
  digest,
  station = "",
  record_time = "",
}: {
  eventId: string;
  digest: string;
  station?: string;
  record_time?: string;
}) {
  const [check, setCheck] = useState<Alignment | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const ctl = new AbortController();
    setCheck(null);
    setFailed(false);
    const timer = setTimeout(() => {
      api<Alignment>(
        "document-match",
        { digest, event_id: eventId, fields: { station, record_time } },
        ctl.signal,
      )
        .then((r) => {
          if (!ctl.signal.aborted) setCheck(r);
        })
        .catch(() => {
          if (!ctl.signal.aborted) setFailed(true);
        });
    }, 200);
    return () => {
      clearTimeout(timer);
      ctl.abort();
    };
  }, [station, record_time, digest, eventId]);
  if (!check) return failed ? <small>当前服务未返回比对结果，请人工核对站点、时间。</small> : null;
  return (
    <div className="image-match" role="status" data-caution={check.context_only}>
      <b>
        {stationText[check.station]} · {timeText[check.time]}
      </b>
      <span>
        事件　{check.station_name}　{time(check.start)} 至 {time(check.end)} UTC
      </span>
      {check.context_only && <span>请核对原图，修正识别错误。按当前内容纳入时，这份资料仅作背景。</span>}
    </div>
  );
}

export function EvidenceImage({
  src,
  filename,
  anchors,
}: {
  src: string;
  filename: string;
  anchors: Anchor[];
}) {
  const [active, setActive] = useState<Anchor>();
  const [zoom, magnify] = useState(1),
    [turn, rotate] = useState(0);
  const box = active && anchors.includes(active) ? active.box : undefined;
  return (
    <div className="document-preview">
      <div className="image-tools">
        <b title={filename}>{filename}</b>
        <button aria-label="缩小" disabled={zoom <= 0.5} onClick={() => magnify(zoom - 0.25)}>
          <ZoomOut size={17} />
        </button>
        <button
          title="恢复原图"
          onClick={() => {
            magnify(1);
            rotate(0);
          }}
        >
          {zoom * 100}%
        </button>
        <button aria-label="放大" disabled={zoom >= 3} onClick={() => magnify(zoom + 0.25)}>
          <ZoomIn size={17} />
        </button>
        <button aria-label="旋转" onClick={() => rotate((turn + 90) % 360)}>
          <RotateCw size={17} />
        </button>
        <a href={src} target="_blank" rel="noreferrer" title="打开原图核对">
          <Maximize2 size={17} />
        </a>
      </div>
      <div className="image-viewport">
        <div style={{ width: zoom * 100 + "%", height: zoom * 100 + "%" }}>
          <div
            className="source-box"
            data-turned={!!(turn % 180)}
            style={{
              transform: "rotate(" + turn + "deg)",
              maxWidth: turn % 180 ? "min(100%,100cqh)" : "100%",
              maxHeight: turn % 180 ? "min(100%,100cqw)" : "100%",
            }}
          >
            <img src={src} alt={"原始资料：" + filename} />
            {box && (
              <div
                className="anchor-mark"
                style={{
                  left: box[0] / 10 + "%",
                  top: box[1] / 10 + "%",
                  width: (box[2] - box[0]) / 10 + "%",
                  height: (box[3] - box[1]) / 10 + "%",
                }}
              />
            )}
          </div>
        </div>
      </div>
      {!!anchors.length && (
        <div className="anchor-picks">
          <small>模型标注 · 点击对照</small>
          {anchors.map((a, i) => (
            <button key={i} aria-pressed={a === active} onClick={() => setActive(a === active ? undefined : a)}>
              {a.quote}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

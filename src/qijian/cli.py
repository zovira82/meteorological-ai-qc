import argparse
import json
import sys

from .paths import project_path, setup_runtime


def parser():
    p = argparse.ArgumentParser(description="气检：离线历史观测质检；默认保留原始观测")
    p.add_argument("--config", help="项目内 JSON 配置路径")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("demo-check", help="仅在内存验证模拟数据，不保存数据或模型")
    inspect = sub.add_parser("inspect", help="检查规范 CSV 结构和缺测")
    inspect.add_argument("input")
    qc = sub.add_parser("qc", help="对项目内规范 CSV 质检，建议另存")
    qc.add_argument("input")
    qc.add_argument("--output", default="reports/assessment.csv")
    qc.add_argument("--model", help="本项目自行训练的 models/*.joblib")
    qc.add_argument("--trust-model", action="store_true")
    convert = sub.add_parser("convert-noaa", help="转换 NOAA Global Hourly CSV，不自动去重")
    convert.add_argument("input")
    convert.add_argument("--output", required=True)
    fetch = sub.add_parser("fetch-noaa", help="显式下载有限站点年文件；不会随界面或 demo 自动执行")
    fetch.add_argument("--stations", nargs="+", required=True)
    fetch.add_argument("--year", type=int, required=True)
    fetch.add_argument("--max-mb", type=int, default=12)
    exp = sub.add_parser("experiment", help="顺序运行基线/分类器/消融，默认仅在内存计算")
    exp.add_argument("--input", help="项目内历史观测 CSV；不提供时用全合成天气")
    exp.add_argument("--gated-fusion", action="store_true", help="增加硬约束与极端分层阈值融合，验证集选策略")
    exp.add_argument("--train-end", default="2024-07-05T00:00:00Z")
    exp.add_argument("--validation-end", default="2024-07-09T00:00:00Z")
    exp.add_argument("--embargo-hours", type=float, default=12)
    exp.add_argument("--save", action="store_true", help="显式保存报告、切分、注入清单与模型")
    exp.add_argument("--run-name", default="simulation")
    exp.add_argument("--model-name", default="fault_model")
    return p


def main(argv=None):
    setup_runtime()
    args = parser().parse_args(argv)
    # Import numerical stack after resource/cache environment is set.
    from .config import load_config
    from .experiment import run_experiment
    from .noaa import fetch_global_hourly, parse_global_hourly
    from .pipeline import assess, export_assessment, load_model, save_model
    from .schema import describe, read_csv
    from .synthetic import demo_weather, inject_faults

    try:
        cfg = load_config(args.config)
        if args.command == "demo-check":
            original = demo_weather(cfg.seed, stations=4, hours=72)
            frame, _labels, ledger = inject_faults(original, cfg, partition="test")
            result, _ = assess(frame, cfg)
            print(json.dumps({"mode": "纯模拟、内存执行", "data": describe(frame),
                              "injected_windows": len(ledger), "flagged": int(result.flagged.sum()),
                              "original_unchanged": bool(original.temp_c.equals(demo_weather(cfg.seed, 4, 72).temp_c))},
                             ensure_ascii=False, indent=2))
        elif args.command == "inspect":
            print(json.dumps(describe(read_csv(args.input, cfg.max_rows)), ensure_ascii=False, indent=2))
        elif args.command == "qc":
            model = None
            if args.model:
                model, cfg, _ = load_model(args.model, trusted=args.trust_model)
            frame = read_csv(args.input, cfg.max_rows)
            if project_path(args.input) == project_path(args.output):
                raise ValueError("质检结果不能覆盖输入原始文件")
            result, _ = assess(frame, cfg, model)
            export_assessment(result, args.output)
            print(f"完成 {len(result)} 行，标记 {int(result.flagged.sum())} 行；原始值保留，结果：{args.output}")
        elif args.command == "convert-noaa":
            if project_path(args.input) == project_path(args.output):
                raise ValueError("转换结果不能覆盖原始 NOAA 文件")
            parse_global_hourly(args.input, max_rows=cfg.max_rows).to_csv(
                project_path(args.output, mkdir=True), index=False, encoding="utf-8-sig")
            print(f"已转换：{args.output}")
        elif args.command == "fetch-noaa":
            print(json.dumps(fetch_global_hourly(args.stations, args.year, max_bytes_per_station=args.max_mb*1_000_000),
                             ensure_ascii=False, indent=2))
        elif args.command == "experiment":
            frame = read_csv(args.input, cfg.max_rows) if args.input else demo_weather(cfg.seed)
            result, model, ledger, predictions, split = run_experiment(
                frame, cfg, args.train_end, args.validation_end,
                embargo_hours=args.embargo_hours, observational=bool(args.input), include_gated=args.gated_fusion)
            if args.save:
                if not args.run_name.replace("_", "").replace("-", "").isalnum():
                    raise ValueError("run-name 只能包含字母、数字、下划线、短横线")
                directory = project_path(f"reports/{args.run_name}")
                if directory.exists():
                    raise FileExistsError("实验目录已存在，请更换 --run-name")
                from .evaluation import render_report
                from .review import dataset_digest
                model_path = save_model(model, cfg, name=args.model_name,
                                        metadata={"mode": result["mode"], "split": result["split"],
                                                  "dataset_sha256": dataset_digest(frame),
                                                  "environment": result["environment"]})
                directory.mkdir(parents=True)
                (directory/"metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                (directory/"injection_ledger.json").write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
                (directory/"实验结果.md").write_text(render_report(result), encoding="utf-8")
                assignments = frame[["row_id", "station_id", "time"]].copy()
                assignments["partition"] = split
                assignments.to_csv(directory/"split.csv", index=False)
                predictions.drop(columns="row_id").to_csv(directory/"test_predictions.csv", index=True)
                print(f"已保存报告与模型：{directory} / {model_path}")
            print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    except (ValueError, TypeError, OSError, KeyError) as exc:
        print(f"执行失败：{exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


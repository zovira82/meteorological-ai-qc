"""Explicit release allowlist; never copy credentials, caches or human receipts."""
from pathlib import Path
import hashlib,json,re,shutil,subprocess,zipfile
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT/'提交材料'/'气象智核_WEB_运行与源码'


def main():
    TARGET.mkdir(parents=True,exist_ok=True)
    items=[]
    for name in ['fusion_model.py','multimodal.py','model_transport.py','event_query.py','server.py','analytics.py','agent.py','event_engine.py','evidence_metrics.py','temporal_analysis.py','assessment_guard.py','knowledge_base.py','connection_store.py',
                 'launch_observatory.py','launch_original.py','launch_legacy.py','setup_observatory.ps1','打开气象智核.bat','README.md',
                 'requirements-web.txt','requirements-lock.txt','.env.example','.gitignore','.gitattributes','package.json','package-lock.json','tsconfig.json','vite.config.js','index.html']:
        items.append(ROOT/name)
    for folder in ['src','app','configs','dist','data/web_demo','models/v2_innovation/continuous_four_station_20261029','models/web_fusion','reports/web_fusion_20261115','output/multimodal_examples','docs/paper_assets','docs/paper_sources','docs/ai_upgrade_runs']:
        items.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    items.extend((ROOT/'web').glob('*.tsx'));items.extend((ROOT/'web').glob('*.ts'));items.append(ROOT/'web/observatory.css');items.append(ROOT/'web/visual-workspace.css')
    for name in ['test_fusion_scene.py','test_multimodal_upgrade.py','test_analytics.py','test_upgrade.py','test_event_visuals.py','test_native_events.py','test_observatory.py','test_events.py','test_web_agent.py','test_v6_console_engine.py']:
        items.append(ROOT/'tests'/name)
    for name in ['verify_document_impact.py','compare_candidate_models.py','check_fusion_stability.py','run_continuous_four_station_qc.py','verify_multimodal_live.py','evaluate_web_upgrade.py','evaluate_live_ai.py','serve_acceptance.py','browser_acceptance_final.js','browser_responsive.js','browser_navigation.js','build_submission_draft.py','revise_technical_from_original.py','browser_visuals_final.js','browser_chart_link.js','build_paper_figures.py','build_paper_from_template.py','inspect_paper_template.py','refine_paper_system_figures.py','check_paper_layout.py','build_ai_disclosure.py','paper_math.py','build_interface_guide.py','capture_document_pages.js']:
        items.append(ROOT/'scripts'/name)
    for name in ['document_impact_live_20261115.json','document_impact_attempts_20261115.json','图片证据与工作区改进_20261115.md','model_comparison_20261115.json','model_stability_20261115.json','scene_vision_live_20261115.json','模型升级与视觉取证_20261115.md','multimodal_live_check.json','multimodal_live_attempts.json','paper_requirements.txt','绘图来源与排版依据.md','论文版配图索引.json','论文版式验收_20261114.json','提交材料进度.md','核心能力升级真实记录_20261114.md','演示视频分镜与讲稿.md','真实开发记录索引.md','WEB升级验收_20261114.json',
                 '发行包复现验收_20261114.json','原方案修订验收_20261114.json','原方案逐章修订说明_20261114.md','analytics_performance.json','图表恢复与界面验收_20261114.json','传智杯提交清单与AIC改编说明.md','AI工具使用说明_传智杯WEB.md','图表恢复真实记录_20261114.md','evaluation_current.json','evaluation_residual_v1.json','evaluation_residual_v2.json','evaluation_ensemble_v3.json','live_ai_evaluation.json']:
        items.append(ROOT/'docs'/name)
    items.extend((ROOT/'output/playwright').glob('current-*.png'))
    # These small legacy snapshots are needed by the documented regression checks.
    for name in ['reports/v2_innovation/run_20261016/real_background_predictions.csv','reports/v2_innovation/run_20261016/holdout_predictions.csv',
                 'data/real_noaa_v1/observations.csv','data/v2_innovation/holdout_reserved.csv']:
        items.append(ROOT/name)
    live=json.loads((ROOT/'docs/live_ai_evaluation.json').read_text(encoding='utf-8'))
    for run in live['runs']:
        if run.get('report_file'):items.append(ROOT/run['report_file'])
    for name in ['visual-home-final.png','weatherqc-work.png','weatherqc-review-panel.png','visual-stats-space.png','visual-stats-features.png','visual-stations.png','visual-methods.png','weatherqc-algorithms.png','weatherqc-review.png']:
        items.append(ROOT/'output/playwright'/name)
    for source in dict.fromkeys(items):
        if not source.is_file():raise RuntimeError('Missing release dependency: '+str(source.relative_to(ROOT)))
        if source.suffix in ('.py','.ts','.tsx','.json','.md','.ps1','.bat') or source.name=='.env.example':
            if re.search(rb'sk-[A-Za-z0-9_-]{24,}',source.read_bytes()):raise RuntimeError('Possible credential in '+str(source.relative_to(ROOT)))
        dest=TARGET/source.relative_to(ROOT);dest.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(source,dest)
    for name in ['气象智核-系统界面与操作说明.docx','气象智核-系统界面与操作说明.pdf','气象智核-技术方案.docx','气象智核-技术方案.pdf','气象智核-论文版正文.md','气象智核-技术说明.pdf','气象智核-AI工具使用说明.pdf','气象智核-技术说明正文.md','气象智核-技术方案编辑源.json']:
        items.append(ROOT/'提交材料'/name)
        dest=TARGET/'提交材料'/name;dest.parent.mkdir(exist_ok=True);shutil.copy2(ROOT/'提交材料'/name,dest)
    shutil.copy2(ROOT/'提交材料/气象智核-技术说明.pdf',TARGET/'气象智核-技术说明.pdf')
    history=TARGET/'真实开发历史.bundle'
    subprocess.run(['git','bundle','create',str(history),'--all'],cwd=ROOT,check=True)
    release_paths={TARGET/p.relative_to(ROOT) for p in items}|{TARGET/'气象智核-技术说明.pdf',history}
    manifest={str(p.relative_to(TARGET)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(release_paths)}
    (TARGET/'release_manifest.json').write_text(json.dumps({'name':'气象智核——AI驱动的气象观测质控与复核系统',
        'git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'note':'实际工作树源码与真实提交历史分别保留。包含已保存真实模型演示报告；不包含密钥、缓存、人工复核记录或完整历史归档。',
        'files':manifest},ensure_ascii=False,indent=2),encoding='utf-8')
    target=ROOT/'提交材料/气象智核-软件及工程源码.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(release_paths|{TARGET/'release_manifest.json'}):
            z.write(p,str(Path(TARGET.name)/p.relative_to(TARGET)))
    print(json.dumps({'files':len(manifest),'zip_bytes':target.stat().st_size,'zip_sha256':hashlib.sha256(target.read_bytes()).hexdigest()},ensure_ascii=False))


if __name__=='__main__':main()

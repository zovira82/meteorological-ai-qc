// Verified extracts of docs/multimodal_live_check.json and docs/document_impact_live_20261115.json (E7).
export const record = {
  "model": "deepseek-flash",
  "fields": {
    "document_type": "模拟巡检记录（仅用于软件功能测试）",
    "station": "北京大兴 CHI0000ZBAD",
    "record_time": "2023-12-21 18:00 UTC",
    "equipment": "温度传感器",
    "observed_text": "模拟巡检记录·仅用于软件功能测试；非真实维护资料，不代表设备实际故障；记录：核对接线，未发现明显松动。",
    "maintenance": "本次未更换传感器，建议复测。",
    "uncertainty": ""
  },
  "impact": {
    "document_id": "synthetic-inspection-acceptance",
    "effect": "暂未改变判断",
    "evidence_ids": [
      "E7",
      "E1",
      "E2",
      "E3"
    ],
    "finding": "该文件标注为“模拟巡检记录·仅用于软件功能测试；非真实维护资料，不代表设备实际故障”，记载记录时间为2023-12-21 18:00 UTC、设备为温度传感器，内容为“核对接线，未发现明显松动”，并注明本次未更换传感器、建议复测。",
    "if_not_supported": "若真实巡检发现接线松动、进水或污染，或并行比对仍显示偏离持续，则升级到传感器与校准检查。",
    "if_supported": "若真实巡检确认接线正常且并行比对一致、偏离消失，则转向局地暴露或资料处理因素，不再断言校准偏差。",
    "next_check": "若需用于实际复核，先补拍摄时间、拍摄人与传感器编号，再安排参考仪器并行比对与清理前后残差复测。",
    "reasoning": "在模拟场景中，若该记录属实，接线外观正常只能降低明显松脱的排查优先级，不能排除间歇接触问题，也不能解释事件期相对邻站的负向偏离；由于它是模拟资料，不改变真实事件的故障确认或优先级。",
    "scope": "模拟演示"
  },
  "conclusion": "证据不足",
  "count": 24,
  "matched": 24,
  "start": "2023-12-21T14:00:00+00:00",
  "end": "2023-12-22T02:00:00+00:00",
  "tokens": 1036,
  "id": "c5dc9a6b7a0f01d84810",
  "checked": "2026-11-15T04:01:16.155455+00:00",
  "reported": "2026-11-15T11:23:11.862728+00:00"
};

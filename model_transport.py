"""Streaming tool response assembly; never expose unvalidated draft verdicts."""
import json
import time
import requests


class InvestigationCancelled(Exception):
    pass


class TruncatedResponse(ValueError):
    pass


def compact(value):
    """Lossless tabular encoding avoids repeating keys in every observation."""
    if isinstance(value, list):
        if len(value) >= 6 and all(isinstance(x, dict) for x in value):
            keys = list(value[0])
            if all(list(x) == keys for x in value):
                return {'encoding': 'table', 'columns': keys, 'rows': [[compact(x[k]) for k in keys] for x in value]}
        return [compact(x) for x in value]
    if isinstance(value, dict):
        return {k: compact(v) for k, v in value.items()}
    return value


def streamed_completion(payload, key, job, post=None):
    started = time.monotonic()
    with (post or requests.post)('https://api.deepseek.com/chat/completions',
            headers={'Authorization': 'Bearer ' + key},
            json={**payload, 'stream': True, 'stream_options': {'include_usage': True}},
            timeout=(10, 30), stream=True) as response:
        if response.status_code != 200:
            raise ValueError(f'DeepSeek 请求失败（HTTP {response.status_code}），请检查密钥、余额或模型名称。')
        calls, content, usage, model, size = {}, '', {}, payload['model'], 0
        finished = False
        truncated = False
        for line in response.iter_lines(chunk_size=256):
            if job.get('cancel_requested'):
                raise InvestigationCancelled()
            if time.monotonic() - started > 100:
                raise ValueError('本轮响应超时，请重试')
            if not line or not line.startswith(b'data:'):
                continue
            raw = line[5:].strip()
            if raw == b'[DONE]':
                finished = True
                break
            data = json.loads(raw)
            model = data.get('model', model)
            if data.get('usage'):
                usage = data['usage']
            for choice in data.get('choices', []):
                if choice.get('finish_reason') == 'length':truncated = True
                if choice.get('finish_reason') in ('stop', 'tool_calls'):
                    finished = True
                delta = choice.get('delta', {})
                content += delta.get('content') or ''
                for part in delta.get('tool_calls', []):
                    call = calls.setdefault(part['index'], {'id': '', 'type': 'function', 'function': {'name': '', 'arguments': ''}})
                    if part.get('id'):
                        call['id'] = part['id']
                    for field in ('name', 'arguments'):
                        fragment = part.get('function', {}).get(field, '')
                        call['function'][field] += fragment
                        size += len(fragment)
                job['received_chars'] = size + len(content)
                job['stage'] = '模型正在返回结构化报告' if any(c['function']['name'] == 'submit_assessment' for c in calls.values()) else '模型正在选择取证工具'
        if truncated:
            raise TruncatedResponse('模型本轮输出达到长度限制，未保存截断报告')
        if not finished:
            raise ValueError('模型响应中断，未保存不完整结论，请重试')
        return {'model': model, 'usage': usage, 'choices': [{'message': {'role': 'assistant', 'content': content or None, 'tool_calls': [calls[k] for k in sorted(calls)]}}]}

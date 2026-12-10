import logging
import os
import re
from datetime import date

import http_client as requests
from safe_logging import redact, register_secret

MAX_DESP_BYTES = 32768
TRUNCATION_SUFFIX = '\n\n...(内容过长已截断)'
_SENDKEY_RE = re.compile(r'^scx-([1-9][0-9]{0,19})-([A-Za-z0-9]+)$')


def _truncate_utf8(text, max_bytes=MAX_DESP_BYTES):
    if len(text.encode('utf-8')) <= max_bytes:
        return text
    suffix_bytes = TRUNCATION_SUFFIX.encode('utf-8')
    if max_bytes < len(suffix_bytes):
        return text.encode('utf-8')[:max_bytes].decode('utf-8', errors='ignore')
    budget = max_bytes - len(suffix_bytes)
    prefix = text.encode('utf-8')[:budget].decode('utf-8', errors='ignore').rstrip()
    return prefix + TRUNCATION_SUFFIX


def _format_serverchan_desp(all_logs):
    if not all_logs:
        return '今日无可用账号或无输出'
    lines = []
    for item in all_logs:
        lines.extend(item.replace('\r\n', '\n').splitlines())
    return _truncate_utf8('  \n'.join(line.rstrip() for line in lines), MAX_DESP_BYTES)


def push_serverchan_max(all_logs):
    sendkey = os.environ.get('SERVERCHAN_SENDKEY', '').strip()
    if not sendkey:
        return None
    register_secret(sendkey)
    match = _SENDKEY_RE.fullmatch(sendkey)
    if not match:
        raise ValueError('Server酱 Max SendKey 格式应为 scx-<uid>-<token>')
    api = f'https://{match.group(1)}.max.ft07.com/v1/send'
    payload = {
        'title': f'森空岛自动签到结果 - {date.today().isoformat()}',
        'desp': _format_serverchan_desp(all_logs),
    }
    headers = {'Authorization': f'Bearer {sendkey}'}
    response = requests.post(api, json=payload, headers=headers)
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError('Server酱 Max 返回格式不正确')
    message_id = data.get('message_id') or data.get('pushid')
    has_error = bool(data.get('error')) or (data.get('code') not in (None, 0, '0'))
    if has_error or not isinstance(message_id, str) or not message_id.strip():
        message = data.get('message') or data.get('error') or data.get('code') or '未知业务错误'
        logging.error('Server酱 Max 推送请求被拒绝：%s', redact(message))
        return False
    logging.info('Server酱 Max 推送请求已被服务端接受')
    return True

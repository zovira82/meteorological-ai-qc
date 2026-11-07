"""Per-user, per-project DeepSeek settings protected by Windows DPAPI."""
import base64
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import tempfile


def settings_path(root):
    identity=hashlib.sha256(str(Path(root).resolve()).casefold().encode()).hexdigest()[:20]
    base=Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData/Local'))
    return base/'QijianAIWeb'/identity/'deepseek.json'


def _protect(data, decrypt=False):
    if os.name!='nt':
        raise ValueError('本机记住连接需要 Windows；其他系统可使用 .env 配置。')
    class Blob(ctypes.Structure):
        _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]
    buffer=ctypes.create_string_buffer(data)
    source=Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)))
    result=Blob()
    crypt=ctypes.WinDLL('crypt32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.LocalFree.argtypes=[ctypes.c_void_p]
    kernel.LocalFree.restype=ctypes.c_void_p
    fn=crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,
                 ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    fn.restype=wintypes.BOOL
    if not fn(ctypes.byref(source),None,None,None,None,1,ctypes.byref(result)):
        raise ValueError('无法读取本机连接，请重新保存密钥。' if decrypt else '无法加密保存本机连接。')
    try:
        return ctypes.string_at(result.data,result.size)
    finally:
        kernel.LocalFree(ctypes.cast(result.data,ctypes.c_void_p))


def load_connection(root):
    path=settings_path(root)
    if not path.exists():return {}
    try:
        value=json.loads(path.read_text(encoding='utf-8'))
        return {'DEEPSEEK_API_KEY':_protect(base64.b64decode(value['protected_key']),True).decode(),
                'DEEPSEEK_MODEL':value['model']}
    except (OSError,ValueError,KeyError,TypeError):
        # Do not expose ciphertext, credential contents or OS exception details.
        return {}


def save_connection(root,key,model):
    key,model=key.strip(),model.strip()
    if not key:raise ValueError('请先输入 API 密钥。')
    if not model:raise ValueError('请填写模型名称。')
    payload={'version':1,'model':model,'protected_key':base64.b64encode(_protect(key.encode())).decode()}
    path=settings_path(root)
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as stream:
            temporary=Path(stream.name)
            json.dump(payload,stream,ensure_ascii=False)
        temporary.replace(path)
    finally:
        if temporary and temporary.exists():temporary.unlink()


def forget_connection(root):
    settings_path(root).unlink(missing_ok=True)

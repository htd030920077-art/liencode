"""Encrypted server-side configuration. No plaintext keys returned to clients."""
import base64, os, json, re
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

def cipher(secret, salt):
    if not isinstance(secret,str) or len(secret)<16: raise ValueError("Mật khẩu máy chủ không đủ dài.")
    return Fernet(base64.urlsafe_b64encode(PBKDF2HMAC(algorithm=hashes.SHA256(),length=32,salt=salt,iterations=600000).derive(secret.encode())))

def encrypt(data, secret):
    salt=os.urandom(16)
    return base64.urlsafe_b64encode(salt).decode()+"."+cipher(secret,salt).encrypt(json.dumps(data,ensure_ascii=False).encode()).decode()

def decrypt(value, secret):
    try:
        salt,token=value.split(".",1)
        data=json.loads(cipher(secret,base64.urlsafe_b64decode(salt)).decrypt(token.encode()))
        if not isinstance(data,dict): raise ValueError()
        return data
    except (InvalidToken,ValueError,TypeError,UnicodeError):
        raise ValueError("Không giải mã được cấu hình API. Kiểm tra khóa mã hóa máy chủ.") from None

def validate_key(key):
    if not isinstance(key,str) or not 8<=len(key)<=2048 or not re.fullmatch(r"[!-~]+",key): raise ValueError("Khóa API không hợp lệ.")
    return key

def validate_model(model):
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,150}",model): raise ValueError("Tên model không hợp lệ.")
    return model

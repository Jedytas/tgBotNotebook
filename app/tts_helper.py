import json
import requests
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()

SERVICE_ACCOUNT_KEY_PATH = "authorized_key.json"
FOLDER_ID = os.getenv("YANDEX_FOLDER_ID")
IAM_TOKEN_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
TTS_API_URL = "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize"


def get_iam_token() -> Optional[str]:
    """Получить IAM токен из service account key"""
    try:
        with open(SERVICE_ACCOUNT_KEY_PATH, 'r') as f:
            key_data = json.load(f)
        
        private_key = key_data.get("private_key")
        service_account_id = key_data.get("service_account_id")
        key_id = key_data.get("id")
        
        if not private_key or not service_account_id or not key_id:
            raise ValueError("Неверный формат ключа сервисного аккаунта")
        
        if "PLEASE DO NOT REMOVE" in private_key:
            lines = private_key.split('\n')
            key_start = None
            for i, line in enumerate(lines):
                if 'BEGIN PRIVATE KEY' in line:
                    key_start = i
                    break
            if key_start is not None:
                private_key = '\n'.join(lines[key_start:])
        
        import jwt
        import datetime
        
        now = datetime.datetime.utcnow()
        payload = {
            "aud": IAM_TOKEN_URL,
            "iss": service_account_id,
            "iat": now,
            "exp": now + datetime.timedelta(hours=1)
        }
        
        headers = {
            "kid": key_id
        }

        encoded_token = jwt.encode(
            payload,
            private_key,
            algorithm="PS256",
            headers=headers
        )
        response = requests.post(
            IAM_TOKEN_URL,
            json={"jwt": encoded_token}
        )
        
        if response.status_code == 200:
            return response.json().get("iamToken")
        else:
            print(f"Ошибка получения IAM токена: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"Ошибка при получении IAM токена: {e}")
        return None


def synthesize_speech(text: str, voice: str = "jane", language: str = "ru-RU", format: str = "oggopus") -> Optional[bytes]:
    """Синтезировать речь из текста с помощью Yandex SpeechKit TTS"""
    if not FOLDER_ID:
        return None
    
    iam_token = get_iam_token()
    if not iam_token:
        return None
    
    headers = {
        "Authorization": f"Bearer {iam_token}",
    }
    
    data = {
        "text": text,
        "lang": language,
        "voice": voice,
        "format": format,
        "folderId": FOLDER_ID
    }
    
    try:
        response = requests.post(
            TTS_API_URL,
            headers=headers,
            data=data,
            timeout=30
        )
        
        if response.status_code == 200:
            return response.content
        
        error_text = response.text
        if response.status_code == 403:
            print(f"❌ Ошибка доступа к SpeechKit TTS (403): Permission denied")
            print(f"   Убедитесь, что сервисный аккаунт имеет роль 'ai.speechkit-tts.user'")
        else:
            print(f"Ошибка запроса к SpeechKit TTS: {response.status_code} - {error_text}")
        return None
        
    except Exception as e:
        print(f"Ошибка при запросе к SpeechKit TTS: {e}")
        return None


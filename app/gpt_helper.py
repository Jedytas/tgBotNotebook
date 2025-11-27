import json
import requests
from typing import Optional
import os
from dotenv import load_dotenv

load_dotenv()

SERVICE_ACCOUNT_KEY_PATH = "authorized_key.json"
FOLDER_ID = os.getenv("YANDEX_FOLDER_ID")

IAM_TOKEN_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
GPT_API_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"


def get_iam_token() -> Optional[str]:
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


def get_task_advice(task_text: str) -> Optional[str]:
    if not FOLDER_ID:
        return None
    
    iam_token = get_iam_token()
    if not iam_token:
        return None
    
    prompt = f"""Ты помощник по планированию и выполнению задач. Пользователь хочет выполнить задачу: "{task_text}"

Дай практические советы и рекомендации по выполнению этой задачи. Ответ должен быть:
- Кратким (3-5 пунктов)
- Конкретным и практичным
- Понятным и структурированным
- На русском языке

Формат ответа: список с эмодзи для каждого пункта."""

    headers = {
        "Authorization": f"Bearer {iam_token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "modelUri": f"gpt://{FOLDER_ID}/yandexgpt-lite/latest",
        "completionOptions": {
            "stream": False,
            "temperature": 0.6,
            "maxTokens": 1000
        },
        "messages": [
            {
                "role": "user",
                "text": prompt
            }
        ]
    }
    
    try:
        response = requests.post(
            GPT_API_URL,
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            if "result" in result and "alternatives" in result["result"]:
                if len(result["result"]["alternatives"]) > 0:
                    return result["result"]["alternatives"][0]["message"]["text"]
        
        error_text = response.text
        if response.status_code == 403:
            try:
                with open(SERVICE_ACCOUNT_KEY_PATH, 'r') as f:
                    sa_data = json.load(f)
                    sa_id = sa_data.get("service_account_id", "неизвестен")
            except:
                sa_id = "неизвестен"
            
            print(f"❌ Ошибка доступа к YandexGPT (403): Permission denied")
            print(f"   Убедитесь, что сервисный аккаунт имеет роль 'ai.languageModels.user'")
            print(f"   Service Account ID: {sa_id}")
            print(f"   Инструкция: https://console.yandex.cloud/ -> IAM -> Сервисные аккаунты -> {sa_id} -> Роли")
        else:
            print(f"Ошибка запроса к YandexGPT: {response.status_code} - {error_text}")
        return None
        
    except Exception as e:
        print(f"Ошибка при запросе к YandexGPT: {e}")
        return None


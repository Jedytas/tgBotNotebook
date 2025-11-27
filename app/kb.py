from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


def get_main_menu():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Мои задачи")],
            [KeyboardButton(text="Добавить задачу")],
            [KeyboardButton(text="🎤 Голосовой ввод")]
        ],
        resize_keyboard=True
    )
    return keyboard


def get_tasks_inline_keyboard(tasks):
    keyboard = []
    
    for task in tasks:
        status = "✅" if task.is_completed else "⏳"
        task_text = task.text[:30] + "..." if len(task.text) > 30 else task.text
        keyboard.append([
            InlineKeyboardButton(
                text=f"{status} {task_text}",
                callback_data=f"task_{task.id}"
            )
        ])
    
    keyboard.append([
        InlineKeyboardButton(text="🔊 Озвучить все задачи", callback_data="tts_all_tasks")
    ])
    
    keyboard.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_task_actions_keyboard(task_id: int):
    keyboard = [
        [
            InlineKeyboardButton(text="✏️ Редактировать", callback_data=f"edit_{task_id}"),
            InlineKeyboardButton(text="✅ Выполнить", callback_data=f"complete_{task_id}")
        ],
        [
            InlineKeyboardButton(text="🤖 Совет к выполнению", callback_data=f"help_{task_id}")
        ],
        [
            InlineKeyboardButton(text="🔊 Прослушать", callback_data=f"tts_task_{task_id}")
        ],
        [
            InlineKeyboardButton(text="🔙 Назад к списку", callback_data="back_to_tasks")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


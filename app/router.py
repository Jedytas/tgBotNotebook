from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, Voice, FSInputFile
from aiogram.fsm.context import FSMContext
from db.request import get_db, get_user_tasks, add_task, get_task_by_id, update_task, delete_task
from kb import get_main_menu, get_tasks_inline_keyboard, get_task_actions_keyboard
from states import TaskStates
from gpt_helper import get_task_advice
from speechkit_helper import recognize_speech
from tts_helper import synthesize_speech
import asyncio
import requests
import io
import tempfile
import os

router = Router()


@router.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    await state.clear()
    text = "🤖 Менеджер задач\n\nУправляйте своими задачами на день!"
    await message.answer(text, reply_markup=get_main_menu())


@router.message(F.text == "Мои задачи")
async def show_tasks(message: Message, state: FSMContext):
    """Показать список задач пользователя в виде кнопок"""
    await state.clear()
    
    user_id = message.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        tasks = get_user_tasks(db, user_id)
        
        if not tasks:
            text = "📝 У вас пока нет задач.\n\nДобавьте новую задачу, нажав на кнопку 'Добавить задачу'!"
            await message.answer(text, reply_markup=get_main_menu())
        else:
            text = "📋 Ваши задачи:\n\nВыберите задачу для управления:"
            await message.answer(text, reply_markup=get_tasks_inline_keyboard(tasks))
    finally:
        db.close()


@router.message(F.text == "Добавить задачу")
async def add_task_start(message: Message, state: FSMContext):
    """Начать процесс добавления задачи"""
    await state.clear()
    await message.answer("✍️ Введите текст задачи:", reply_markup=None)
    await state.set_state(TaskStates.waiting_for_task_text)


@router.message(TaskStates.waiting_for_task_text)
async def add_task_process(message: Message, state: FSMContext):
    """Обработать текст задачи"""
    if message.text in ["/start", "Мои задачи", "Добавить задачу", "Выход"]:
        return
    
    user_id = message.from_user.id
    task_text = message.text.strip()
    
    if not task_text:
        await message.answer("❌ Текст задачи не может быть пустым. Пожалуйста, введите задачу:")
        return
    
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        add_task(db, user_id, task_text)
        await message.answer(f"✅ Задача добавлена: {task_text}", reply_markup=get_main_menu())
        await state.clear()
    finally:
        db.close()


@router.message(F.text == "🎤 Голосовой ввод")
async def voice_input_start(message: Message, state: FSMContext):
    """Начать процесс голосового ввода задачи"""
    await state.clear()
    await message.answer(
        "🎤 Отправьте голосовое сообщение с вашей задачей!\n\n"
        "Я распознаю речь и добавлю задачу автоматически.",
        reply_markup=None
    )


@router.message(F.voice)
async def process_voice_message(message: Message, state: FSMContext):
    """Обработать голосовое сообщение и добавить задачу"""
    voice = message.voice

    processing_msg = await message.answer("🔄 Распознаю речь...")
    
    try:
        bot = message.bot
        file = await bot.get_file(voice.file_id)
        if not file.file_path:
            raise Exception("Не удалось получить путь к файлу")
        file_url = f"https://api.telegram.org/file/bot{bot.token}/{file.file_path}"
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            requests.get,
            file_url
        )
        if response.status_code != 200:
            raise Exception(f"Не удалось скачать файл: {response.status_code}")
        audio_data = response.content
        loop = asyncio.get_event_loop()
        recognized_text = await loop.run_in_executor(
            None, 
            recognize_speech, 
            audio_data
        )
        if not recognized_text or not recognized_text.strip():
            await processing_msg.delete()
            await message.answer(
                "❌ Не удалось распознать речь. Попробуйте еще раз или используйте текстовый ввод.",
                reply_markup=get_main_menu()
            )
            return
        user_id = message.from_user.id
        task_text = recognized_text.strip()
        db_gen = get_db()
        db = next(db_gen)
        try:
            add_task(db, user_id, task_text)
            await processing_msg.delete()
            await message.answer(
                f"✅ Задача добавлена из голосового сообщения:\n\n{task_text}",
                reply_markup=get_main_menu()
            )
        finally:
            db.close()
    except Exception as e:
        print(f"Ошибка при обработке голосового сообщения: {e}")
        try:
            await processing_msg.delete()
        except:
            pass
        await message.answer(
            "❌ Произошла ошибка при обработке голосового сообщения. Попробуйте еще раз.",
            reply_markup=get_main_menu()
        )


@router.message(F.text == "Выход")
async def exit_to_main(message: Message, state: FSMContext):
    """Вернуться в главное меню"""
    await state.clear()
    text = "🤖 Менеджер задач\n\nУправляйте своими задачами на день!"
    await message.answer(text, reply_markup=get_main_menu())

@router.callback_query(F.data == "back_to_main")
async def callback_back_to_main(callback: CallbackQuery, state: FSMContext):
    """Вернуться в главное меню из списка задач"""
    await state.clear()
    text = "🤖 Менеджер задач\n\nУправляйте своими задачами на день!"
    await callback.message.delete()
    await callback.message.answer(text, reply_markup=get_main_menu())
    await callback.answer()


@router.callback_query(F.data == "back_to_tasks")
async def callback_back_to_tasks(callback: CallbackQuery, state: FSMContext):
    """Вернуться к списку задач"""
    await state.clear()
    
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        tasks = get_user_tasks(db, user_id)
        
        if not tasks:
            text = "📝 У вас пока нет задач.\n\nДобавьте новую задачу, нажав на кнопку 'Добавить задачу'!"
            await callback.message.edit_text(text)
            await callback.message.answer(text, reply_markup=get_main_menu())
        else:
            text = "📋 Ваши задачи:\n\nВыберите задачу для управления:"
            await callback.message.edit_text(text, reply_markup=get_tasks_inline_keyboard(tasks))
        await callback.answer()
    finally:
        db.close()


@router.callback_query(F.data.startswith("task_"))
async def callback_task_select(callback: CallbackQuery):
    """Обработка выбора задачи"""
    task_id = int(callback.data.split("_")[1])
    
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        task = get_task_by_id(db, task_id, user_id)
        
        if task:
            status = "✅ Выполнена" if task.is_completed else "⏳ В процессе"
            text = f"📝 Задача:\n\n{task.text}\n\nСтатус: {status}"
            await callback.message.edit_text(text, reply_markup=get_task_actions_keyboard(task_id))
        else:
            await callback.answer("❌ Задача не найдена", show_alert=True)
    finally:
        db.close()


@router.callback_query(F.data.startswith("complete_"))
async def callback_task_complete(callback: CallbackQuery, state: FSMContext):
    """Выполнить (удалить) задачу"""
    task_id = int(callback.data.split("_")[1])
    
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        task = get_task_by_id(db, task_id, user_id)
        
        if task:
            delete_task(db, task_id, user_id)
            await callback.answer("✅ Задача выполнена и удалена!")
            tasks = get_user_tasks(db, user_id)
            
            if not tasks:
                text = "📝 У вас пока нет задач.\n\nДобавьте новую задачу, нажав на кнопку 'Добавить задачу'!"
                await callback.message.edit_text(text)
                await callback.message.answer(text, reply_markup=get_main_menu())
            else:
                text = "📋 Ваши задачи:\n\nВыберите задачу для управления:"
                await callback.message.edit_text(text, reply_markup=get_tasks_inline_keyboard(tasks))
        else:
            await callback.answer("❌ Задача не найдена", show_alert=True)
    finally:
        db.close()


@router.callback_query(F.data.startswith("edit_"))
async def callback_task_edit_start(callback: CallbackQuery, state: FSMContext):
    """Начать редактирование задачи"""
    task_id = int(callback.data.split("_")[1])
    
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        task = get_task_by_id(db, task_id, user_id)
        
        if task:
            await state.update_data(task_id=task_id)
            await state.set_state(TaskStates.waiting_for_edit_text)
            await callback.message.edit_text(f"✍️ Текущий текст задачи:\n\n{task.text}\n\nВведите новый текст задачи:")
            await callback.answer()
        else:
            await callback.answer("❌ Задача не найдена", show_alert=True)
    finally:
        db.close()


@router.message(TaskStates.waiting_for_edit_text)
async def edit_task_process(message: Message, state: FSMContext):
    """Обработать новый текст задачи"""
    if message.text in ["/start", "Мои задачи", "Добавить задачу", "Выход"]:
        await state.clear()
        if message.text == "/start":
            text = "🤖 Менеджер задач\n\nУправляйте своими задачами на день!"
            await message.answer(text, reply_markup=get_main_menu())
        return
    
    data = await state.get_data()
    task_id = data.get("task_id")
    
    if not task_id:
        await message.answer("❌ Ошибка: задача не найдена")
        await state.clear()
        return
    
    new_text = message.text.strip()
    
    if not new_text:
        await message.answer("❌ Текст задачи не может быть пустым. Пожалуйста, введите новый текст:")
        return
    
    user_id = message.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        if update_task(db, task_id, user_id, new_text):
            await message.answer(f"✅ Задача обновлена: {new_text}", reply_markup=get_main_menu())
            await state.clear()
        else:
            await message.answer("❌ Ошибка: не удалось обновить задачу", reply_markup=get_main_menu())
            await state.clear()
    finally:
        db.close()


@router.callback_query(F.data.startswith("help_"))
async def callback_task_help(callback: CallbackQuery):
    """Получить советы по выполнению задачи от YandexGPT"""
    task_id = int(callback.data.split("_")[1])
    
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        task = get_task_by_id(db, task_id, user_id)
        
        if not task:
            await callback.answer("❌ Задача не найдена", show_alert=True)
            return
        await callback.answer("🤖 Генерирую советы...")
        loop = asyncio.get_event_loop()
        advice = await loop.run_in_executor(None, get_task_advice, task.text)
        
        if advice:
            text = f"📝 Задача: {task.text}\n\n🤖 Советы по выполнению:\n\n{advice}"
            await callback.message.edit_text(text, reply_markup=get_task_actions_keyboard(task_id))
        else:
            await callback.answer(
                "❌ Не удалось получить советы. Проверьте настройки YandexGPT.", 
                show_alert=True
            )
    finally:
        db.close()


@router.callback_query(F.data == "tts_all_tasks")
async def callback_tts_all_tasks(callback: CallbackQuery):
    """Озвучить все задачи пользователя"""
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        tasks = get_user_tasks(db, user_id)
        
        if not tasks:
            await callback.answer("📝 У вас нет задач для озвучивания", show_alert=True)
            return
        await callback.answer("🔊 Генерирую аудио...")
        task_texts = []
        for i, task in enumerate(tasks, 1):
            if task.is_completed:
                task_texts.append(f"Задача {i}: {task.text}. Статус: выполнена.")
            else:
                task_texts.append(f"Задача {i}: {task.text}.")
        full_text = "Ваши задачи:\n\n" + "\n".join(task_texts)
        if len(full_text) > 5000:
            full_text = full_text[:5000] + "..."
        loop = asyncio.get_event_loop()
        audio_data = await loop.run_in_executor(
            None,
            synthesize_speech,
            full_text
        )
        if not audio_data:
            await callback.answer("❌ Не удалось озвучить задачи", show_alert=True)
            return
        with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as tmp_file:
            tmp_file.write(audio_data)
            tmp_path = tmp_file.name
        try:
            voice_file = FSInputFile(tmp_path, filename="tasks.ogg")
            sent_message = await callback.message.answer_voice(voice_file, caption="🔊 Ваши задачи")
            async def delete_after_delay():
                await asyncio.sleep(60)
                try:
                    await sent_message.delete()
                except:
                    pass
            asyncio.create_task(delete_after_delay())
        finally:
            try:
                os.unlink(tmp_path)
            except:
                pass
                
    finally:
        db.close()


@router.callback_query(F.data.startswith("tts_task_"))
async def callback_tts_task(callback: CallbackQuery):
    """Озвучить одну задачу"""
    task_id = int(callback.data.split("_")[2])
    
    user_id = callback.from_user.id
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        task = get_task_by_id(db, task_id, user_id)
        
        if not task:
            await callback.answer("❌ Задача не найдена", show_alert=True)
            return
        await callback.answer("🔊 Генерирую аудио...")
        if task.is_completed:
            text_to_speak = f"Задача: {task.text}. Статус: выполнена."
        else:
            text_to_speak = f"Задача: {task.text}."
        loop = asyncio.get_event_loop()
        audio_data = await loop.run_in_executor(
            None,
            synthesize_speech,
            text_to_speak
        )
        if not audio_data:
            await callback.answer("❌ Не удалось озвучить задачу", show_alert=True)
            return
        with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as tmp_file:
            tmp_file.write(audio_data)
            tmp_path = tmp_file.name
        try:
            voice_file = FSInputFile(tmp_path, filename="task.ogg")
            sent_message = await callback.message.answer_voice(voice_file, caption=f"🔊 {task.text}")
            async def delete_after_delay():
                await asyncio.sleep(60)
                try:
                    await sent_message.delete()
                except:
                    pass
            asyncio.create_task(delete_after_delay())
        finally:
            try:
                os.unlink(tmp_path)
            except:
                pass
                
    finally:
        db.close()


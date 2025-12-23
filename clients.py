# clients.py
import asyncio
import os
from telethon import TelegramClient, events
from dotenv import load_dotenv
from keyboards import Keyboards
from handlers.menu_commands import start_command, show_menu
from handlers.button_handlers import handle_button_callback, user_states
from handlers.basic_commands import stop_forward, show_status, show_progress, reset_progress
from handlers.collection_commands import add_collect_channel, start_collect, clear_all_channels, confirm_clear_all_channels, remove_specific_channel_direct, check_completed_channels, confirm_delete_completed_channels
from handlers.realtime_commands import start_realtime_collect, stop_realtime_collect, show_realtime_status, handle_realtime_collect, delete_realtime_channel, delete_specific_realtime_channel
from handlers.text_commands import toggle_filter_buttons, toggle_filter_links, set_additional_text, clear_additional_text, show_additional_text
from handlers.target_commands import add_target_channel, list_target_channels, remove_target_channel, clear_all_targets, set_main_target_channel
from handlers.collection_commands import add_target_to_collect_channel, show_channel_detail, set_realtime_target_for_channel
from handlers.channel_management_commands import manage_channel_menu, batch_set_targets, remove_target_from_channel
from handlers.keyword_handlers import (
    manage_delete_keywords, manage_filter_keywords,
    add_keyword, view_keywords, remove_keyword,
    clear_keywords, confirm_clear_keywords, handle_keyword_input,
    keyword_states
)
from shared import get_user_config, update_user_config
from config import save_config
from tasks import restore_interrupted_tasks
from utils import delete_messages_after_delay
from private_messaging import send_to_user_private

# -------------------- 加载配置 --------------------
load_dotenv()

API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")
PHONE_NUMBER = os.getenv("PHONE_NUMBER")

if not all([API_ID, API_HASH, BOT_TOKEN, PHONE_NUMBER]):
    raise ValueError("请检查 .env 文件，API_ID/API_HASH/BOT_TOKEN/PHONE_NUMBER 是否正确")

# -------------------- 客户端 --------------------
bot_client = TelegramClient("bot_session", API_ID, API_HASH)
user_client = TelegramClient("user_session", API_ID, API_HASH)

# 创建下载目录
os.makedirs("downloads", exist_ok=True)

# ============================================================
# 消息处理器（处理用户文本输入）
# ============================================================
async def handle_user_message(event, bot_client, user_client):
    """处理用户发送的文本消息"""
    user_id = event.sender_id
    message_text = event.message.text
    
    print(f"[DEBUG] 收到用户消息: 用户 {user_id}, 内容: {message_text}")
    
    # 先检查关键词状态
    if user_id in keyword_states:
        user_state = keyword_states[user_id]
        
        # 检查状态是否过期（5分钟）
        if asyncio.get_event_loop().time() - user_state["timestamp"] > 300:
            del keyword_states[user_id]
            await send_to_user_private(
                bot_client, user_id,
                "⏰ 关键词操作已超时，请重新开始。",
                user_client, 5
            )
            return
        
        # 处理关键词输入
        await handle_keyword_input(event, bot_client, user_client)
        return
    
    # 检查普通用户状态
    if user_id in user_states:
        user_state = user_states[user_id]
        
        # 检查状态是否过期（5分钟）
        if asyncio.get_event_loop().time() - user_state["timestamp"] > 300:
            del user_states[user_id]
            await send_to_user_private(
                bot_client, user_id,
                "⏰ 操作已超时，请重新开始。",
                user_client, 5
            )
            return
        
        # 根据状态处理用户输入
        if user_state["state"] == "waiting_for_channel_link":
            # 处理添加频道
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用添加频道函数
            await add_collect_channel(mock_event, bot_client, user_client)
            
            # 显示频道列表
            from handlers.menu_commands import show_channel_list
            user_config = get_user_config(str(user_id))
            await show_channel_list(bot_client, user_id, user_config)
        
        elif user_state["state"] == "waiting_for_channel_index":
            # 处理移除频道（通过索引）
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用移除频道函数
            await remove_specific_channel_direct(mock_event, bot_client, user_client)
            
            # 显示频道列表
            from handlers.menu_commands import show_channel_list
            user_config = get_user_config(str(user_id))
            await show_channel_list(bot_client, user_id, user_config)
        
        elif user_state["state"] == "waiting_for_global_text":
            # 处理添加全局文案
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用添加文案函数
            await set_additional_text(mock_event, bot_client, user_client)
            
            # 显示设置菜单
            from handlers.menu_commands import show_settings_menu
            await show_settings_menu(bot_client, user_id)
        
        elif user_state["state"] == "waiting_for_realtime_channel":
            # 处理开始实时采集
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用开始实时采集函数
            await start_realtime_collect(mock_event, bot_client, user_client)
            
            # 显示实时采集菜单
            from handlers.menu_commands import show_realtime_menu
            await show_realtime_menu(bot_client, user_id)
        
        elif user_state["state"] == "waiting_for_target_link":
            # 处理添加目标频道
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用添加目标频道函数
            await add_target_channel(mock_event, bot_client, user_client)
            
            # 显示目标频道菜单
            from handlers.button_handlers import show_target_menu
            # 创建模拟事件对象
            mock_query_event = type('obj', (object,), {
                'query': type('obj', (object,), {'sender_id': user_id})()
            })()
            await show_target_menu(mock_query_event, bot_client)
        
        elif user_state["state"] == "waiting_for_target_index":
            # 处理移除目标频道（通过索引）
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用移除目标频道函数
            await remove_target_channel(mock_event, bot_client, user_client)
            
            # 显示目标频道菜单
            from handlers.button_handlers import show_target_menu
            # 创建模拟事件对象
            mock_query_event = type('obj', (object,), {
                'query': type('obj', (object,), {'sender_id': user_id})()
            })()
            await show_target_menu(mock_query_event, bot_client)
        
        elif user_state["state"] == "waiting_for_main_target":
            # 处理设置主要目标频道
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用设置主要目标频道函数
            await set_main_target_channel(mock_event, bot_client, user_client)
            
            # 显示目标频道菜单
            from handlers.button_handlers import show_target_menu
            # 创建模拟事件对象
            mock_query_event = type('obj', (object,), {
                'query': type('obj', (object,), {'sender_id': user_id})()
            })()
            await show_target_menu(mock_query_event, bot_client)
        
        elif user_state["state"] == "waiting_for_collect_target":
            # 处理为采集频道添加目标频道
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用添加目标到采集频道函数
            await add_target_to_collect_channel(mock_event, bot_client, user_client)
            
            # 显示频道管理菜单
            from handlers.menu_commands import show_channel_list
            user_config = get_user_config(str(user_id))
            await show_channel_list(bot_client, user_id, user_config)
        
        elif user_state["state"] == "waiting_for_realtime_target":
            # 处理设置实时转发目标
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用设置实时转发目标函数
            await set_realtime_target_for_channel(mock_event, bot_client, user_client)
            
            # 显示频道管理菜单
            from handlers.menu_commands import show_channel_list
            user_config = get_user_config(str(user_id))
            await show_channel_list(bot_client, user_id, user_config)
        
        elif user_state["state"] == "waiting_for_channel_detail":
            # 处理查看频道详情
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用查看频道详情函数
            await show_channel_detail(mock_event, bot_client, user_client)
        
        elif user_state["state"] == "waiting_for_remove_target_from":
            # 处理从采集频道移除目标
            class MockEvent:
                def __init__(self, user_id, message_text):
                    self.chat_id = user_id
                    self.sender_id = user_id
                    self.pattern_match = type('obj', (object,), {
                        'group': lambda self, index: message_text if index == 1 else None
                    })()
                    self.message = event.message
            
            mock_event = MockEvent(user_id, message_text)
            
            # 删除用户状态
            del user_states[user_id]
            
            # 调用移除目标函数
            await remove_target_from_channel(mock_event, bot_client, user_client)
        
        # 删除用户的消息
        try:
            await event.message.delete()
        except:
            pass
        
        return
    
    # 如果不是状态处理，检查是否是命令
    if message_text.startswith('/'):
        # 处理 /cancel 命令
        if message_text.lower() == '/cancel':
            # 检查是否有任何状态
            if user_id in user_states:
                del user_states[user_id]
                await send_to_user_private(
                    bot_client, user_id,
                    "✅ 操作已取消。",
                    user_client, 5
                )
            elif user_id in keyword_states:
                del keyword_states[user_id]
                await send_to_user_private(
                    bot_client, user_id,
                    "✅ 关键词操作已取消。",
                    user_client, 5
                )
            else:
                await send_to_user_private(
                    bot_client, user_id,
                    "ℹ️ 没有需要取消的操作。",
                    user_client, 5
                )
            
            # 显示主菜单
            await bot_client.send_message(
                user_id,
                "📱 **主菜单**\n请选择要执行的操作：",
                buttons=Keyboards.get_main_menu()
            )
        
        # 删除用户的消息
        try:
            await event.message.delete()
        except:
            pass

# ============================================================
# 注册事件处理器
# ============================================================
def register_handlers():
    # 主菜单命令
    @bot_client.on(events.NewMessage(pattern=r'^/start$'))
    async def handle_start(event):
        await start_command(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/menu$'))
    async def handle_menu(event):
        await show_menu(event, bot_client, user_client)
    
    # 首先注册关键词管理回调处理器（在通用回调之前）
    @bot_client.on(events.CallbackQuery(pattern=r'^manage_delete_keywords$'))
    async def handle_manage_delete_keywords(event):
        await manage_delete_keywords(event, bot_client, user_client)
    
    @bot_client.on(events.CallbackQuery(pattern=r'^manage_filter_keywords$'))
    async def handle_manage_filter_keywords(event):
        await manage_filter_keywords(event, bot_client, user_client)
    
    @bot_client.on(events.CallbackQuery(pattern=r'^add_keyword_(delete|filter)$'))
    async def handle_add_keyword(event):
        await add_keyword(event, bot_client, user_client)
    
    @bot_client.on(events.CallbackQuery(pattern=r'^view_keywords_(delete|filter)$'))
    async def handle_view_keywords(event):
        await view_keywords(event, bot_client, user_client)
    
    @bot_client.on(events.CallbackQuery(pattern=r'^remove_keyword_(delete|filter)$'))
    async def handle_remove_keyword(event):
        await remove_keyword(event, bot_client, user_client)
    
    @bot_client.on(events.CallbackQuery(pattern=r'^clear_keywords_(delete|filter)$'))
    async def handle_clear_keywords(event):
        await clear_keywords(event, bot_client, user_client)
    
    @bot_client.on(events.CallbackQuery(pattern=r'^confirm_clear_(delete|filter)_keywords$'))
    async def handle_confirm_clear_keywords(event):
        await confirm_clear_keywords(event, bot_client, user_client)
    
    # 按钮回调处理器 - 处理其他所有按钮
    @bot_client.on(events.CallbackQuery())
    async def handle_callback_query(event):
        try:
            # 获取回调数据
            callback_data = event.data.decode('utf-8') if event.data else ''
            
            # 检查是否是关键词相关的回调（这些已经在上面的特定处理器中处理了）
            if callback_data.startswith(('manage_', 'add_keyword_', 'view_keywords_', 'remove_keyword_', 'clear_keywords_', 'confirm_clear_')):
                return  # 已经由特定处理器处理，跳过
            
            # 传递给通用按钮处理器
            await handle_button_callback(event, bot_client, user_client)
        except Exception as e:
            print(f"[ERROR] 回调处理器异常: {e}")
            import traceback
            traceback.print_exc()
    
    # 用户消息处理器（用于处理文本输入）
    @bot_client.on(events.NewMessage(func=lambda e: e.is_private and not e.message.text.startswith('/')))
    async def handle_private_message(event):
        await handle_user_message(event, bot_client, user_client)
    
    # 保留原有的命令处理器（兼容性）
    @bot_client.on(events.NewMessage(pattern=r'^/stop$'))
    async def handle_stop(event):
        await stop_forward(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/status$'))
    async def handle_status(event):
        await show_status(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/progress$'))
    async def handle_progress(event):
        await show_progress(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/reset_progress$'))
    async def handle_reset_progress(event):
        await reset_progress(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/pdcj (.+)$'))
    async def handle_add_collect_channel(event):
        await add_collect_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/cjls$'))
    async def handle_start_collect(event):
        await start_collect(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/pdcj_clear$'))
    async def handle_clear_all_channels(event):
        await clear_all_channels(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/pdcj_confirm_clear$'))
    async def handle_confirm_clear_all_channels(event):
        await confirm_clear_all_channels(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/pdcj_remove (.+)$'))
    async def handle_remove_specific_channel_direct(event):
        await remove_specific_channel_direct(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/delcj$'))
    async def handle_check_completed_channels(event):
        await check_completed_channels(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/delcj_confirm$'))
    async def handle_confirm_delete_completed_channels(event):
        await confirm_delete_completed_channels(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/sscj (.+)$'))
    async def handle_start_realtime_collect(event):
        await start_realtime_collect(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/endsscj$'))
    async def handle_stop_realtime_collect(event):
        await stop_realtime_collect(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/sscj_status$'))
    async def handle_show_realtime_status(event):
        await show_realtime_status(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/delsscj$'))
    async def handle_delete_realtime_channel(event):
        await delete_realtime_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/delsscj (.+)$'))
    async def handle_delete_specific_realtime_channel(event):
        await delete_specific_realtime_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/glan$'))
    async def handle_toggle_filter_buttons(event):
        await toggle_filter_buttons(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/gllj$'))
    async def handle_toggle_filter_links(event):
        await toggle_filter_links(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/tjwa (.+)$'))
    async def handle_set_additional_text(event):
        await set_additional_text(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/tjwa_clear$'))
    async def handle_clear_additional_text(event):
        await clear_additional_text(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/tjwa_show$'))
    async def handle_show_additional_text(event):
        await show_additional_text(event, bot_client, user_client)
    
    # 新增：目标频道命令
    @bot_client.on(events.NewMessage(pattern=r'^/add_target (.+)$'))
    async def handle_add_target(event):
        await add_target_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/list_targets$'))
    async def handle_list_targets(event):
        await list_target_channels(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/remove_target (.+)$'))
    async def handle_remove_target(event):
        await remove_target_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/clear_targets$'))
    async def handle_clear_targets(event):
        await clear_all_targets(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/set_main_target(?: (.+))?$'))
    async def handle_set_main_target(event):
        await set_main_target_channel(event, bot_client, user_client)
    
    # 新增：采集频道目标管理命令
    @bot_client.on(events.NewMessage(pattern=r'^/add_target_to (.+)$'))
    async def handle_add_target_to_channel(event):
        await add_target_to_collect_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/channel_detail (.+)$'))
    async def handle_show_channel_detail(event):
        await show_channel_detail(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/set_realtime_target (.+)$'))
    async def handle_set_realtime_target(event):
        await set_realtime_target_for_channel(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/manage_channels$'))
    async def handle_manage_channels(event):
        await manage_channel_menu(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/batch_set_targets (.+)$'))
    async def handle_batch_set_targets(event):
        await batch_set_targets(event, bot_client, user_client)
    
    @bot_client.on(events.NewMessage(pattern=r'^/remove_target_from (.+)$'))
    async def handle_remove_target_from(event):
        await remove_target_from_channel(event, bot_client, user_client)
    
    # 实时采集事件处理器（保持不变）
    @user_client.on(events.NewMessage())
    async def handle_realtime_collect_event(event):
        # 导入shared模块中的所有实时采集配置
        from shared import realtime_collecting_config as all_users_realtime_config
        
        # 遍历所有用户的实时采集配置
        for user_id_str, user_channels in all_users_realtime_config.items():
            if user_channels:
                try:
                    user_config = get_user_config(user_id_str)
                    await handle_realtime_collect(
                        event, user_client, 
                        user_config["realtime_collecting_config"],
                        user_config["filter_buttons"],
                        user_config["filter_links"],
                        user_config["global_additional_text"],
                        user_config["channels_to_collect"]
                    )
                except Exception as e:
                    print(f"[ERROR] 处理用户 {user_id_str} 的实时采集时出错: {e}")
                    import traceback
                    traceback.print_exc()

    @bot_client.on(events.NewMessage(pattern=r'^/set_interval (.+)$'))
    async def handle_set_interval(event):
        await set_forward_interval(event, bot_client, user_client)

    @bot_client.on(events.NewMessage(pattern=r'^/interval_info$'))
    async def handle_interval_info(event):
        await show_forward_interval(event, bot_client, user_client)

# ============================================================
# 启动客户端
# ============================================================
async def start_clients():
    try:
        # 启动用户客户端
        await user_client.start(phone=PHONE_NUMBER)
        print("✅ 用户客户端已启动")
        
        # 确认登录信息
        me = await user_client.get_me()
        print(f"[DEBUG] 当前登录用户: {me.first_name}, username: {me.username}, id: {me.id}")
        
        # 启动 Bot 客户端
        await bot_client.start(bot_token=BOT_TOKEN)
        print("✅ Bot客户端已启动")
        
        # 注册事件处理器
        register_handlers()
        
        # 新增：程序重启后自动恢复未完成的任务
        await restore_interrupted_tasks(bot_client, user_client)
        
        print("🚀 程序已启动，等待命令...")
        print("📱 使用 /start 或 /menu 打开按钮菜单")
        
        # 运行直到断开连接
        await asyncio.gather(
            user_client.run_until_disconnected(),
            bot_client.run_until_disconnected()
        )
        
    except Exception as e:
        print(f"[ERROR] 客户端启动异常: {e}")
        import traceback
        traceback.print_exc()
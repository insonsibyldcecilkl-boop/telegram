# handlers/button_handlers.py
from telethon import events, Button  # 添加 Button 导入
import asyncio
from keyboards import Keyboards
from shared import get_user_config, update_user_config
from config import save_config, load_progress, save_progress
from handlers.menu_commands import (
    show_settings_menu, show_text_settings_menu, show_realtime_menu,
    show_cleanup_menu, show_channel_list, show_help
)
from handlers.collection_commands import (
    add_collect_channel, start_collect, clear_all_channels,
    confirm_clear_all_channels, remove_specific_channel_direct,
    check_completed_channels, confirm_delete_completed_channels,
    add_target_to_collect_channel, show_channel_detail, set_realtime_target_for_channel,
    start_collect_process  # 新增导入
)
from handlers.basic_commands import (
    stop_forward, show_status, show_progress, reset_progress
)
from handlers.text_commands import (
    toggle_filter_buttons, toggle_filter_links,
    set_additional_text, clear_additional_text, show_additional_text
)
from handlers.realtime_commands import (
    start_realtime_collect, stop_realtime_collect,
    show_realtime_status, delete_realtime_channel, delete_specific_realtime_channel
)
from handlers.target_commands import (
    add_target_channel, list_target_channels, remove_target_channel,
    clear_all_targets, set_main_target_channel
)
from handlers.channel_management_commands import (
    manage_channel_menu, batch_set_targets, remove_target_from_channel
)
from tasks import schedule_forward, fetch_channel_history
from private_messaging import send_to_user_private
from utils import answer_callback_query  # 添加导入

# 存储用户状态的临时字典
user_states = {}  # {user_id: {"state": "waiting_for_channel", "data": {...}}}

# ============================================================
# 按钮回调处理器
# ============================================================
async def handle_button_callback(event, bot_client, user_client):
    """处理所有按钮回调"""
    try:
        user_id = event.sender_id
        data = event.data.decode() if isinstance(event.data, bytes) else event.data
        
        print(f"[DEBUG] 按钮回调: 用户 {user_id}, 数据: {data}")
        
        # 使用兼容性函数应答回调
        await answer_callback_query(event, "处理中...")
        
        # 通知Telegram我们已经收到回调
        try:
            # 使用空文本回答，避免显示"操作已处理"
            await event.answer(text='', alert=False)
        except Exception as e:
            print(f"[WARN] 无法answer回调: {e}")
        
        # 获取消息ID和聊天ID用于编辑
        msg_id = None
        chat_id = None
        try:
            # 尝试从事件中获取消息ID和聊天ID
            msg_id = event.message_id
            chat_id = event.chat_id if event.chat_id else user_id
        except:
            # 如果无法获取，使用用户ID作为聊天ID
            chat_id = user_id
            print("[WARN] 无法获取消息ID，使用用户ID作为聊天ID")
        
        # 主菜单相关按钮
        if data == "main_menu":
            await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 设置菜单相关按钮
        elif data == "settings_menu":
            await show_settings_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "text_settings":
            await show_text_settings_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "filter_buttons":
            await toggle_filter_buttons_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "filter_links":
            await toggle_filter_links_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "realtime_settings":
            await show_realtime_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 文本设置相关按钮
        elif data == "add_global_text":
            await add_global_text_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "clear_global_text":
            await clear_global_text_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "view_global_text":
            await show_additional_text_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 实时采集相关按钮
        elif data == "realtime_menu":
            await show_realtime_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "start_realtime":
            await start_realtime_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "stop_realtime":
            await stop_realtime_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "realtime_status":
            await show_realtime_status_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "manage_realtime":
            await manage_realtime_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 清理操作相关按钮
        elif data == "cleanup_menu":
            await show_cleanup_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "clear_collection":
            await clear_collection_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "remove_single_channel":
            await remove_single_channel_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "delete_completed":
            await delete_completed_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 目标频道管理相关按钮
        elif data == "target_menu":
            await show_target_menu(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "add_target":
            await add_target_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "list_targets":
            await list_targets_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "remove_target":
            await remove_target_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "set_main_target":
            await set_main_target_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "clear_targets":
            await clear_targets_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 频道管理相关按钮
        elif data == "show_channel_detail":
            await show_channel_detail_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "add_target_to_channel":
            await add_target_to_channel_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "set_realtime_target":
            await set_realtime_target_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "remove_target_from":
            await remove_target_from_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "batch_set_targets":
            await batch_set_targets_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "manage_channels":
            await manage_channels_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 主功能按钮
        elif data == "add_channel":
            await add_channel_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "channel_list":
            await channel_list_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data.startswith("channel_page_"):
            page = int(data.split("_")[2])
            await channel_list_callback(bot_client, user_id, chat_id, msg_id, user_client, page)
        elif data.startswith("channel_detail_"):
            parts = data.split("_")
            channel_link = "_".join(parts[2:-1])
            page = int(parts[-1])
            await channel_detail_callback(bot_client, user_id, chat_id, msg_id, user_client, channel_link, page)
        elif data.startswith("remove_channel_"):
            channel_link = data[15:]
            await remove_channel_callback(bot_client, user_id, chat_id, msg_id, user_client, channel_link)
        
        # 快速设置目标按钮 - 新增功能
        elif data.startswith("set_target_quick_"):
            # 格式: set_target_quick_频道链接_全局索引_页码
            parts = data.split("_")
            if len(parts) >= 6:
                # 频道链接可能包含下划线，所以需要特殊处理
                # 找到包含 "https://" 或 "t.me/" 或 "@" 的部分
                channel_link_parts = parts[3:-2]  # 取出频道链接部分
                channel_link = "_".join(channel_link_parts)
                channel_index = int(parts[-2])
                page = int(parts[-1])
                
                await quick_set_target_callback(bot_client, user_id, channel_link, channel_index, page, chat_id, msg_id, user_client)
            else:
                print(f"[WARN] 无法解析 set_target_quick 数据: {data}")
                await send_to_user_private(
                    bot_client, user_id,
                    "❌ 操作失败，请重试",
                    user_client, 5
                )
        
        elif data.startswith("select_target_"):
            # 格式: select_target_频道链接_目标索引_页码
            parts = data.split("_")
            if len(parts) >= 5:
                # 频道链接可能包含下划线
                channel_link_parts = parts[2:-2]  # 取出频道链接部分
                channel_link = "_".join(channel_link_parts)
                target_index = int(parts[-2])
                page = int(parts[-1])
                
                await set_target_for_channel(bot_client, user_id, channel_link, target_index, page, chat_id, msg_id, user_client)
            else:
                print(f"[WARN] 无法解析 select_target 数据: {data}")
                await send_to_user_private(
                    bot_client, user_id,
                    "❌ 操作失败，请重试",
                    user_client, 5
                )
        
        elif data == "no_action":
            # 无操作按钮，什么都不做
            pass
        
        elif data == "start_collect":
            await start_collect_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "stop_forward":
            await stop_forward_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "check_status":
            await check_status_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "check_progress":
            await check_progress_callback(bot_client, user_id, chat_id, msg_id, user_client)
        elif data == "reset_progress":
            await reset_progress_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 帮助信息
        elif data == "show_help":
            await show_help_callback(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 处理确认继续启动转发（针对部分频道没有目标的情况）
        elif data == "confirm_start_without_targets":
            await handle_confirm_start_without_targets(bot_client, user_id, chat_id, msg_id, user_client)
        
        # 确认对话框
        elif data.startswith("confirm_"):
            await handle_confirmation(bot_client, user_id, chat_id, msg_id, user_client, data)
        
        # 如果未匹配任何按钮，显示主菜单
        else:
            print(f"[WARN] 未识别的按钮数据: {data}")
            await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
        
    except Exception as e:
        print(f"[ERROR] 处理按钮回调失败: {e}")
        import traceback
        traceback.print_exc()
        
        # 发送错误消息
        try:
            await send_to_user_private(
                bot_client, user_id,
                f"❌ 操作失败: {str(e)[:200]}",
                user_client, 10
            )
        except Exception as send_error:
            print(f"[ERROR] 无法发送错误消息: {send_error}")

# ============================================================
# 新增函数：处理确认继续启动转发
# ============================================================

async def handle_confirm_start_without_targets(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理确认继续启动转发（针对部分频道没有目标的情况）"""
    try:
        # 检查用户状态
        if user_id not in user_states or user_states[user_id]["state"] != "waiting_for_start_confirmation":
            await send_to_user_private(bot_client, user_id, "❌ 操作已超时，请重新开始", user_client, 5)
            return
        
        user_state = user_states[user_id]
        user_config_id = str(user_id)
        user_config = get_user_config(user_config_id)
        
        # 更新配置
        update_user_config(user_config_id, active_target_channels=True)
        save_config({})  # 保存配置
        
        # 删除确认消息
        try:
            if "confirm_msg_id" in user_state:
                await bot_client.delete_messages(chat_id, [user_state["confirm_msg_id"]])
        except:
            pass
        
        # 开始采集转发
        await start_collect_process(bot_client, user_client, user_id, user_config_id, user_config)
        
        # 清除用户状态
        if user_id in user_states:
            del user_states[user_id]
        
        # 显示主菜单
        await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
        
    except Exception as e:
        print(f"[ERROR] 处理确认继续失败: {e}")
        await send_to_user_private(bot_client, user_id, f"❌ 操作失败: {str(e)[:200]}", user_client, 5)

# ============================================================
# 菜单显示回调函数
# ============================================================

async def show_main_menu(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示主菜单"""
    try:
        message = "📱 **主菜单**\n请选择要执行的操作："
        buttons = Keyboards.get_main_menu()
        
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, message, buttons=buttons)
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, message, buttons=buttons)
        
    except Exception as e:
        print(f"[ERROR] 显示主菜单失败: {e}")

async def show_settings_menu_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示设置菜单"""
    user_config = get_user_config(str(user_id))
    
    settings_info = (
        "⚙️ **设置菜单**\n\n"
        f"📝 **全局文案**: {'✅ 已设置' if user_config['global_additional_text'] else '❌ 未设置'}\n"
        f"🔘 **按钮过滤**: {'✅ 开启' if user_config['filter_buttons'] else '❌ 关闭'}\n"
        f"🔗 **链接过滤**: {'✅ 开启' if user_config['filter_links'] else '❌ 关闭'}\n"
        f"📡 **实时采集**: {len(user_config['realtime_collecting_config'])} 个频道\n"
    )
    
    try:
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, settings_info, buttons=Keyboards.get_settings_menu())
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, settings_info, buttons=Keyboards.get_settings_menu())
        
    except Exception as e:
        print(f"[ERROR] 显示设置菜单失败: {e}")

async def show_text_settings_menu_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示文本设置菜单"""
    user_config = get_user_config(str(user_id))
    
    text_info = (
        "📝 **文案设置菜单**\n\n"
        f"当前文案: {user_config['global_additional_text'][:50] + '...' if len(user_config['global_additional_text']) > 50 else user_config['global_additional_text'] or '未设置'}\n\n"
        "📌 添加全局文案后，所有转发的消息都会在末尾添加此文案。"
    )
    
    try:
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, text_info, buttons=Keyboards.get_text_settings_menu())
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, text_info, buttons=Keyboards.get_text_settings_menu())
        
    except Exception as e:
        print(f"[ERROR] 显示文本设置菜单失败: {e}")

async def show_realtime_menu_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示实时采集菜单"""
    user_config = get_user_config(str(user_id))
    
    realtime_info = (
        "📡 **实时采集菜单**\n\n"
        f"当前监听: {len(user_config['realtime_collecting_config'])} 个频道\n"
        f"状态: {'✅ 运行中' if user_config['realtime_collecting_config'] else '⏸️ 已停止'}\n\n"
        "📌 实时采集会监听指定频道的新消息，并立即转发到当前群组。"
    )
    
    try:
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, realtime_info, buttons=Keyboards.get_realtime_menu())
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, realtime_info, buttons=Keyboards.get_realtime_menu())
        
    except Exception as e:
        print(f"[ERROR] 显示实时采集菜单失败: {e}")

async def show_cleanup_menu_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示清理操作菜单"""
    user_config = get_user_config(str(user_id))
    
    cleanup_info = (
        "🗑️ **清理操作菜单**\n\n"
        f"当前采集频道: {len(user_config['channels_to_collect'])} 个\n"
        f"已采集消息: {sum(len(ch['messages']) for ch in user_config['channels_to_collect'].values())} 条\n\n"
        "⚠️ 请谨慎操作，部分操作不可恢复！"
    )
    
    try:
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, cleanup_info, buttons=Keyboards.get_cleanup_menu())
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, cleanup_info, buttons=Keyboards.get_cleanup_menu())
        
    except Exception as e:
        print(f"[ERROR] 显示清理操作菜单失败: {e}")

async def show_target_menu(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示目标频道菜单"""
    try:
        message = "🎯 **目标频道管理**\n\n目标频道是消息要转发到的群组/频道\n请选择要执行的操作："
        
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, message, buttons=Keyboards.get_target_menu())
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, message, buttons=Keyboards.get_target_menu())
        
    except Exception as e:
        print(f"[ERROR] 显示目标菜单失败: {e}")

async def show_help_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """显示帮助信息"""
    help_message = (
        "🤖 **Telegram 频道采集转发机器人帮助**\n\n"
        "📌 **主要功能**\n"
        "1. 批量采集 Telegram 频道的消息\n"
        "2. 自动转发到指定群组\n"
        "3. 实时采集转发新消息\n"
        "4. 支持消息过滤和文案添加\n\n"
        
        "🛠️ **使用方法**\n"
        "1. 使用主菜单按钮进行操作\n"
        "2. 添加要采集的频道\n"
        "3. 设置转发选项\n"
        "4. 开始采集转发\n\n"
        
        "⚙️ **设置选项**\n"
        "• 全局文案：所有消息添加相同文案\n"
        "• 按钮过滤：跳过带按钮的消息\n"
        "• 链接过滤：移除消息中的链接\n\n"
        
        "📊 **状态管理**\n"
        "• 查看当前状态和进度\n"
        "• 暂停/继续转发任务\n"
        "• 重置进度重新开始\n\n"
        
        "💡 **小贴士**\n"
        "• 可以同时采集多个频道\n"
        "• 支持设置采集数量限制\n"
        "• 转发进度会自动保存\n"
        "• 重启后可以恢复任务\n"
    )
    
    try:
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(chat_id, msg_id, help_message, buttons=Keyboards.get_back_button())
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(user_id, help_message, buttons=Keyboards.get_back_button())
        
    except Exception as e:
        print(f"[ERROR] 显示帮助信息失败: {e}")

# ============================================================
# 辅助函数：创建模拟事件对象
# ============================================================

def create_mock_event(user_id, channel_link=None):
    """创建模拟事件对象，包含必要的属性"""
    class MockEvent:
        def __init__(self, user_id, channel_link=None):
            self.chat_id = user_id
            self.sender_id = user_id
            
            # 创建一个 message 对象，其 delete 方法接受参数
            self.message = type('obj', (object,), {
                'delete': lambda *args, **kwargs: None  # 什么都不做，但接受参数
            })()
            
            if channel_link:
                self.pattern_match = type('obj', (object,), {
                    'group': lambda self, index=None: channel_link if index == 1 else None
                })()
            else:
                self.pattern_match = type('obj', (object,), {
                    'group': lambda self, index=None: None
                })()
    
    return MockEvent(user_id, channel_link)

# ============================================================
# 新增：快速设置目标功能
# ============================================================

async def quick_set_target_callback(bot_client, user_id, channel_link, channel_index, page, chat_id=None, msg_id=None, user_client=None):
    """快速设置频道目标（弹出目标选择列表）"""
    user_config = get_user_config(str(user_id))
    
    if not user_config["target_channels"]:
        await send_to_user_private(
            bot_client, user_id,
            "❌ 请先添加目标频道\n\n使用 /add_target <频道链接> 或通过菜单添加目标频道",
            user_client, 10
        )
        return
    
    # 获取频道信息
    channels = user_config["channels_to_collect"]
    if channel_link not in channels:
        await send_to_user_private(bot_client, user_id, "❌ 频道不存在", user_client, 5)
        return
    
    channel_data = channels[channel_link]
    display_name = channel_data.get("display_name", channel_link)
    
    # 获取该频道已设置的目标
    current_targets = channel_data.get("target_channels", [])
    
    # 构建消息
    message = f"🎯 **快速设置目标**\n\n"
    message += f"📥 采集频道: {display_name}\n\n"
    message += "📤 选择目标频道:\n\n"
    
    # 显示目标频道列表
    target_buttons = []
    for i, target_link in enumerate(user_config["target_channels"], 1):
        # 检查是否已经设置为该频道的目标
        is_set = any(t.get('link') == target_link for t in current_targets)
        status = "✅" if is_set else "🔘"
        
        message += f"{i}. {status} {target_link}\n"
        
        # 每行两个按钮
        row_index = (i - 1) // 2
        col_index = (i - 1) % 2
        
        if col_index == 0:
            target_buttons.append([
                Button.inline(f"{status} {i}", f"select_target_{channel_link}_{i-1}_{page}".encode())
            ])
        else:
            if len(target_buttons) > row_index:
                target_buttons[row_index].append(
                    Button.inline(f"{status} {i}", f"select_target_{channel_link}_{i-1}_{page}".encode())
                )
    
    # 如果按钮数为奇数，最后一个行可能只有一个按钮，添加空按钮占位
    if target_buttons and len(target_buttons[-1]) == 1:
        target_buttons[-1].append(Button.inline("   ", b"no_action"))
    
    # 添加操作按钮
    target_buttons.append([
        Button.inline("➕ 添加目标频道", b"add_target"),
        Button.inline("🔙 返回列表", f"channel_page_{page}".encode())
    ])
    
    try:
        if msg_id and chat_id:
            await bot_client.edit_message(chat_id, msg_id, message, buttons=target_buttons)
        else:
            await bot_client.send_message(user_id, message, buttons=target_buttons)
    except Exception as e:
        print(f"[ERROR] 显示目标选择页面失败: {e}")

async def set_target_for_channel(bot_client, user_id, channel_link, target_index, page, chat_id=None, msg_id=None, user_client=None):
    """为频道设置目标"""
    user_config_id = str(user_id)
    user_config = get_user_config(user_config_id)
    
    # 检查目标索引是否有效
    if target_index < 0 or target_index >= len(user_config["target_channels"]):
        await send_to_user_private(bot_client, user_id, "❌ 目标索引无效", user_client, 5)
        return
    
    # 获取目标频道
    target_link = user_config["target_channels"][target_index]
    
    # 更新频道配置
    channels = user_config["channels_to_collect"]
    if channel_link in channels:
        channel_data = channels[channel_link]
        
        # 初始化目标频道列表
        if "target_channels" not in channel_data:
            channel_data["target_channels"] = []
        
        # 检查是否已经存在
        target_exists = any(t.get("link") == target_link for t in channel_data["target_channels"])
        
        if not target_exists:
            # 添加目标
            channel_data["target_channels"].append({
                "link": target_link,
                "index": target_index
            })
            
            # 如果没有实时目标，设置为这个目标
            if "realtime_target" not in channel_data:
                channel_data["realtime_target"] = {
                    "link": target_link,
                    "index": target_index
                }
            
            # 更新配置
            update_user_config(user_config_id, channels_to_collect=channels)
            save_config({})
            
            # 发送成功消息
            display_name = channel_data.get("display_name", channel_link)
            await send_to_user_private(
                bot_client, user_id,
                f"✅ 已为频道设置目标\n\n"
                f"📥 采集频道: {display_name}\n"
                f"📤 目标频道: {target_link}\n\n"
                f"💡 消息将转发到此目标频道",
                user_client, 10
            )
        else:
            await send_to_user_private(
                bot_client, user_id,
                f"⚠️ 该目标已设置",
                user_client, 5
            )
    else:
        await send_to_user_private(bot_client, user_id, "❌ 频道不存在", user_client, 5)
    
    # 重新显示频道列表
    await channel_list_callback(bot_client, user_id, chat_id, msg_id, user_client, page)

# ============================================================
# 功能回调函数
# ============================================================

async def add_channel_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理添加频道按钮"""
    # 设置用户状态为等待输入频道链接
    user_states[user_id] = {
        "state": "waiting_for_channel_link",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "📥 **添加采集频道**\n\n"
        "请发送要采集的频道链接，格式如下：\n"
        "• https://t.me/username\n"
        "• t.me/username\n"
        "• @username\n"
        "• 频道ID\n\n"
        "可选：在链接后添加数字限制采集数量\n"
        "例如：`https://t.me/example 50`",
        user_client, 0
    )

async def channel_list_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None, page=0):
    """处理频道列表按钮"""
    user_config = get_user_config(str(user_id))
    await show_channel_list(bot_client, user_id, user_config, page)

async def channel_detail_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None, channel_link=None, back_page=0):
    """处理频道详情按钮"""
    user_config = get_user_config(str(user_id))
    
    if channel_link in user_config["channels_to_collect"]:
        channel_data = user_config["channels_to_collect"][channel_link]
        display_name = channel_data.get("display_name", channel_link)
        msg_count = len(channel_data["messages"])
        limit = channel_data.get("limit", "无限制")
        
        # 获取目标频道信息
        target_channels = channel_data.get("target_channels", [])
        
        detail_message = (
            f"📊 **频道详情**\n\n"
            f"📝 名称: {display_name}\n"
            f"🔗 链接: {channel_link}\n"
            f"📊 消息数: {msg_count} 条\n"
            f"⚡ 限制: {limit}\n"
            f"📁 状态: {'✅ 已采集' if msg_count > 0 else '⏳ 未采集'}\n\n"
        )
        
        if target_channels:
            detail_message += f"🎯 **目标频道 ({len(target_channels)} 个):**\n"
            for i, target in enumerate(target_channels, 1):
                detail_message += f"{i}. {target.get('link', '未知')}\n"
        else:
            detail_message += "🎯 **目标频道:** 未设置\n"
        
        # 添加操作提示
        detail_message += f"\n💡 在频道列表中点击 🎯 按钮可快速设置目标"
        
        try:
            # 如果有消息ID，尝试编辑消息
            if msg_id and chat_id:
                try:
                    await bot_client.edit_message(
                        chat_id, msg_id, 
                        detail_message,
                        buttons=Keyboards.get_channel_detail_buttons(channel_link, back_page)
                    )
                    return
                except Exception as edit_error:
                    print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
            
            # 否则发送新消息
            await bot_client.send_message(
                user_id,
                detail_message,
                buttons=Keyboards.get_channel_detail_buttons(channel_link, back_page)
            )
            
        except Exception as e:
            print(f"[ERROR] 显示频道详情失败: {e}")
    else:
        await send_to_user_private(
            bot_client, user_id,
            f"❌ 找不到频道: {channel_link}",
            user_client, 5
        )

async def remove_channel_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None, channel_link=None):
    """处理移除频道按钮"""
    user_config_id = str(user_id)
    
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id, channel_link)
    
    # 调用移除函数
    await remove_specific_channel_direct(mock_event, bot_client, user_client)
    
    # 返回频道列表
    user_config = get_user_config(str(user_id))
    await show_channel_list(bot_client, user_id, user_config)

async def start_collect_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理开始采集按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用开始采集函数
    await start_collect(mock_event, bot_client, user_client)
    
    # 返回主菜单
    await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)

async def stop_forward_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理停止转发按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用停止函数
    await stop_forward(mock_event, bot_client, user_client)
    
    # 返回主菜单
    await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)

async def check_status_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理查看状态按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用状态函数
    await show_status(mock_event, bot_client, user_client)

async def check_progress_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理查看进度按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用进度函数
    await show_progress(mock_event, bot_client, user_client)

async def reset_progress_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理重置进度按钮"""
    # 发送确认对话框
    try:
        message = "⚠️ **确认重置进度**\n\n此操作将重置当前群组的转发进度。\n已转发的消息不会重新转发，但进度会归零。\n\n确定要重置吗？"
        
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(
                    chat_id, msg_id, 
                    message,
                    buttons=Keyboards.get_confirmation_buttons("confirm_reset_progress", "main_menu")
                )
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(
            user_id,
            message,
            buttons=Keyboards.get_confirmation_buttons("confirm_reset_progress", "main_menu")
        )
        
    except Exception as e:
        print(f"[ERROR] 显示重置确认失败: {e}")

async def clear_collection_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理清空采集列表按钮"""
    # 发送确认对话框
    try:
        message = "⚠️ **确认清空采集列表**\n\n此操作将清空所有采集频道的消息数据。\n频道配置会保留，但需要重新采集消息。\n\n确定要清空吗？"
        
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(
                    chat_id, msg_id, 
                    message,
                    buttons=Keyboards.get_confirmation_buttons("confirm_clear_collection", "main_menu")
                )
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(
            user_id,
            message,
            buttons=Keyboards.get_confirmation_buttons("confirm_clear_collection", "main_menu")
        )
        
    except Exception as e:
        print(f"[ERROR] 显示清空确认失败: {e}")

async def remove_single_channel_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理移除单个频道按钮"""
    user_config = get_user_config(str(user_id))
    
    if not user_config["channels_to_collect"]:
        await send_to_user_private(
            bot_client, user_id,
            "📋 当前没有采集频道",
            user_client, 5
        )
        return
    
    # 设置用户状态为等待输入频道索引
    user_states[user_id] = {
        "state": "waiting_for_channel_index",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    # 显示频道列表供用户选择
    await show_channel_list(bot_client, user_id, user_config)

async def delete_completed_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理删除完成频道按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 首先检查完成状态
    await check_completed_channels(mock_event, bot_client, user_client)
    
    # 然后提示确认删除
    try:
        message = "⚠️ 确认删除已完成转发的频道进度吗？"
        
        # 如果有消息ID，尝试编辑消息
        if msg_id and chat_id:
            try:
                await bot_client.edit_message(
                    chat_id, msg_id, 
                    message,
                    buttons=Keyboards.get_confirmation_buttons("confirm_delete_completed", "main_menu")
                )
                return
            except Exception as edit_error:
                print(f"[DEBUG] 无法编辑消息 {msg_id}: {edit_error}")
        
        # 否则发送新消息
        await bot_client.send_message(
            user_id,
            message,
            buttons=Keyboards.get_confirmation_buttons("confirm_delete_completed", "main_menu")
        )
        
    except Exception as e:
        print(f"[ERROR] 显示删除确认失败: {e}")

async def toggle_filter_buttons_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理按钮过滤切换"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用切换函数
    await toggle_filter_buttons(mock_event, bot_client, user_client)
    
    # 返回设置菜单
    await show_settings_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)

async def toggle_filter_links_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理链接过滤切换"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用切换函数
    await toggle_filter_links(mock_event, bot_client, user_client)
    
    # 返回设置菜单
    await show_settings_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)

async def add_global_text_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理添加全局文案按钮"""
    # 设置用户状态为等待输入文案
    user_states[user_id] = {
        "state": "waiting_for_global_text",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "📝 **添加全局文案**\n\n"
        "请发送要添加的全局文案内容：\n\n"
        "📌 所有转发的消息都会在末尾添加此文案。\n"
        "📌 支持多行文本。\n"
        "📌 输入 /cancel 取消操作。",
        user_client, 0
    )

async def clear_global_text_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理清除全局文案按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用清除函数
    await clear_additional_text(mock_event, bot_client, user_client)
    
    # 返回文本设置菜单
    await show_text_settings_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)

async def show_additional_text_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理查看当前文案按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用查看函数
    await show_additional_text(mock_event, bot_client, user_client)

async def start_realtime_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理开始实时采集按钮"""
    # 设置用户状态为等待输入实时采集频道
    user_states[user_id] = {
        "state": "waiting_for_realtime_channel",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "📡 **开始实时采集**\n\n"
        "请发送要实时采集的频道链接：\n"
        "• https://t.me/username\n"
        "• t.me/username\n"
        "• @username\n"
        "• 频道ID\n\n"
        "📌 实时采集会监听频道的新消息并立即转发。",
        user_client, 0
    )

async def stop_realtime_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理停止实时采集按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用停止函数
    await stop_realtime_collect(mock_event, bot_client, user_client)
    
    # 返回实时采集菜单
    await show_realtime_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)

async def show_realtime_status_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理实时采集状态按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用状态函数
    await show_realtime_status(mock_event, bot_client, user_client)

async def manage_realtime_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """管理实时采集源按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用管理函数
    await delete_realtime_channel(mock_event, bot_client, user_client)
    
    # 返回实时采集菜单
    await show_realtime_menu_callback(bot_client, user_id, chat_id, msg_id, user_client)

# ============================================================
# 目标频道管理回调
# ============================================================

async def add_target_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理添加目标频道按钮"""
    # 设置用户状态为等待输入目标频道链接
    user_states[user_id] = {
        "state": "waiting_for_target_link",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "🎯 **添加目标频道**\n\n"
        "请发送要转发的目标频道链接：\n"
        "• https://t.me/username\n"
        "• t.me/username\n"
        "• @username\n"
        "• 频道ID\n"
        "• 群组ID（如 -100xxxxxxxxxx）\n\n"
        "💡 确保机器人已加入该频道/群组并有发送消息权限",
        user_client, 0
    )

async def list_targets_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理查看目标频道列表按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用列表函数
    await list_target_channels(mock_event, bot_client, user_client)

async def remove_target_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理移除目标频道按钮"""
    # 设置用户状态为等待输入目标频道索引
    user_states[user_id] = {
        "state": "waiting_for_target_index",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "🗑️ **移除目标频道**\n\n"
        "请发送要移除的目标频道索引：\n"
        "使用 /list_targets 查看索引\n\n"
        "格式：数字索引（如 1, 2, 3）",
        user_client, 0
    )

async def set_main_target_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理设置主要目标频道按钮"""
    # 设置用户状态为等待输入主要目标频道
    user_states[user_id] = {
        "state": "waiting_for_main_target",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "🔄 **设置主要目标频道**\n\n"
        "请发送要设置为主要目标频道的索引或链接：\n"
        "• 数字索引（如 1, 2, 3）\n"
        "• 频道链接\n\n"
        "💡 主要目标频道将用于实时采集转发",
        user_client, 0
    )

async def clear_targets_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理清空目标频道按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用清空函数
    await clear_all_targets(mock_event, bot_client, user_client)

# ============================================================
# 频道管理回调
# ============================================================

async def show_channel_detail_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理查看频道详情按钮"""
    user_config = get_user_config(str(user_id))
    
    if not user_config["channels_to_collect"]:
        await send_to_user_private(
            bot_client, user_id,
            "📋 当前没有采集频道",
            user_client, 5
        )
        return
    
    # 设置用户状态为等待输入频道索引
    user_states[user_id] = {
        "state": "waiting_for_channel_detail",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "📊 **查看频道详情**\n\n"
        "请发送要查看的采集频道索引：\n"
        "使用 /pdls 查看索引\n\n"
        "格式：数字索引（如 1, 2, 3）",
        user_client, 0
    )

async def add_target_to_channel_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理为采集频道添加目标按钮"""
    # 设置用户状态为等待输入参数
    user_states[user_id] = {
        "state": "waiting_for_collect_target",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "🔗 **为采集频道添加目标**\n\n"
        "请发送采集频道索引和目标频道索引，用空格分隔：\n"
        "格式：<采集索引> <目标索引>\n\n"
        "例如：1 1\n\n"
        "使用 /pdls 查看采集频道索引\n"
        "使用 /list_targets 查看目标频道索引",
        user_client, 0
    )

async def set_realtime_target_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理设置实时转发目标按钮"""
    # 设置用户状态为等待输入参数
    user_states[user_id] = {
        "state": "waiting_for_realtime_target",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "📡 **设置实时转发目标**\n\n"
        "请发送采集频道索引和目标频道索引，用空格分隔：\n"
        "格式：<采集索引> <目标索引>\n\n"
        "例如：1 1\n\n"
        "该频道的实时采集消息将转发到指定目标",
        user_client, 0
    )

async def remove_target_from_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理从采集频道移除目标按钮"""
    user_config = get_user_config(str(user_id))
    
    if not user_config["channels_to_collect"]:
        await send_to_user_private(
            bot_client, user_id,
            "📋 当前没有采集频道",
            user_client, 5
        )
        return
    
    # 设置用户状态为等待输入参数
    user_states[user_id] = {
        "state": "waiting_for_remove_target_from",
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await send_to_user_private(
        bot_client, user_id,
        "🗑️ **从采集频道移除目标**\n\n"
        "请发送采集频道索引和目标频道索引，用空格分隔：\n"
        "格式：<采集索引> <目标索引>\n\n"
        "例如：1 1\n\n"
        "使用 /channel_detail <索引> 查看频道的目标列表",
        user_client, 0
    )

async def batch_set_targets_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理批量设置目标按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用批量设置函数
    await batch_set_targets(mock_event, bot_client, user_client)

async def manage_channels_callback(bot_client, user_id, chat_id=None, msg_id=None, user_client=None):
    """处理频道管理菜单按钮"""
    # 使用修复的模拟事件对象
    mock_event = create_mock_event(user_id)
    
    # 调用管理菜单函数
    await manage_channel_menu(mock_event, bot_client, user_client)

# ============================================================
# 确认对话框处理器
# ============================================================

async def handle_confirmation(bot_client, user_id, chat_id=None, msg_id=None, user_client=None, action=None):
    """处理确认对话框"""
    if action == "confirm_reset_progress":
        # 使用修复的模拟事件对象
        mock_event = create_mock_event(user_id)
        
        # 调用重置函数
        await reset_progress(mock_event, bot_client, user_client)
        
        # 返回主菜单
        await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
    
    elif action == "confirm_clear_collection":
        # 使用修复的模拟事件对象
        mock_event = create_mock_event(user_id)
        
        # 调用清空函数
        await clear_all_channels(mock_event, bot_client, user_client)
        
        # 返回主菜单
        await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
    
    elif action == "confirm_delete_completed":
        # 使用修复的模拟事件对象
        mock_event = create_mock_event(user_id)
        
        # 调用删除完成频道函数
        await confirm_delete_completed_channels(mock_event, bot_client, user_client)
        
        # 返回主菜单
        await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
    
    elif action == "confirm_clear_all_channels":
        # 使用修复的模拟事件对象
        mock_event = create_mock_event(user_id)
        
        # 调用确认清空函数
        await confirm_clear_all_channels(mock_event, bot_client, user_client)
        
        # 返回主菜单
        await show_main_menu(bot_client, user_id, chat_id, msg_id, user_client)
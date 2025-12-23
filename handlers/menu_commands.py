# handlers/menu_commands.py
from telethon import events
import asyncio
from keyboards import Keyboards
from shared import get_user_config
from private_messaging import send_to_user_private, send_to_user_and_delete_command

# ============================================================
# /start 命令 - 显示欢迎信息和主菜单
# ============================================================
async def start_command(event, bot_client, user_client):
    """处理 /start 命令，显示欢迎信息和主菜单"""
    user_private_id = event.sender_id
    
    welcome_message = (
        "🤖 **Telegram 频道采集转发机器人**\n\n"
        "欢迎使用本机器人！您可以通过以下按钮进行操作：\n\n"
        "📥 **采集管理**\n"
        "• 添加采集频道\n"
        "• 查看/管理频道列表\n"
        "• 开始/停止转发\n\n"
        "⚙️ **设置选项**\n"
        "• 全局文案设置\n"
        "• 消息过滤设置\n"
        "• 实时采集配置\n\n"
        "📊 **状态查看**\n"
        "• 查看当前状态\n"
        "• 查看转发进度\n"
        "• 重置进度\n"
    )
    
    try:
        # 发送欢迎消息和按钮菜单
        await bot_client.send_message(
            user_private_id,
            welcome_message,
            buttons=Keyboards.get_main_menu()
        )
        
        # 删除用户的 /start 命令
        try:
            await event.message.delete()
        except:
            pass
        
    except Exception as e:
        print(f"[ERROR] 发送欢迎消息失败: {e}")

# ============================================================
# /menu 命令 - 显示主菜单
# ============================================================
async def show_menu(event, bot_client, user_client):
    """显示主菜单"""
    user_private_id = event.sender_id
    
    try:
        await bot_client.send_message(
            user_private_id,
            "📱 **主菜单**\n请选择要执行的操作：",
            buttons=Keyboards.get_main_menu()
        )
        
        # 删除用户的 /menu 命令
        try:
            await event.message.delete()
        except:
            pass
        
    except Exception as e:
        print(f"[ERROR] 显示菜单失败: {e}")

# ============================================================
# 显示设置菜单
# ============================================================
async def show_settings_menu(bot_client, chat_id, user_config=None):
    """显示设置菜单"""
    if user_config is None:
        user_config = get_user_config(str(chat_id))
    
    settings_info = (
        "⚙️ **设置菜单**\n\n"
        f"📝 **全局文案**: {'✅ 已设置' if user_config['global_additional_text'] else '❌ 未设置'}\n"
        f"🔘 **按钮过滤**: {'✅ 开启' if user_config['filter_buttons'] else '❌ 关闭'}\n"
        f"🔗 **链接过滤**: {'✅ 开启' if user_config['filter_links'] else '❌ 关闭'}\n"
        f"📡 **实时采集**: {len(user_config['realtime_collecting_config'])} 个频道\n"
    )
    
    await bot_client.send_message(
        chat_id,
        settings_info,
        buttons=Keyboards.get_settings_menu()
    )

# ============================================================
# 显示文本设置菜单
# ============================================================
async def show_text_settings_menu(bot_client, chat_id, user_config=None):
    """显示文本设置菜单"""
    if user_config is None:
        user_config = get_user_config(str(chat_id))
    
    text_info = (
        "📝 **文案设置菜单**\n\n"
        f"当前文案: {user_config['global_additional_text'][:50] + '...' if len(user_config['global_additional_text']) > 50 else user_config['global_additional_text'] or '未设置'}\n\n"
        "📌 添加全局文案后，所有转发的消息都会在末尾添加此文案。"
    )
    
    await bot_client.send_message(
        chat_id,
        text_info,
        buttons=Keyboards.get_text_settings_menu()
    )

# ============================================================
# 显示实时采集菜单
# ============================================================
async def show_realtime_menu(bot_client, chat_id, user_config=None):
    """显示实时采集菜单"""
    if user_config is None:
        user_config = get_user_config(str(chat_id))
    
    realtime_info = (
        "📡 **实时采集菜单**\n\n"
        f"当前监听: {len(user_config['realtime_collecting_config'])} 个频道\n"
        f"状态: {'✅ 运行中' if user_config['realtime_collecting_config'] else '⏸️ 已停止'}\n\n"
        "📌 实时采集会监听指定频道的新消息，并立即转发到当前群组。"
    )
    
    await bot_client.send_message(
        chat_id,
        realtime_info,
        buttons=Keyboards.get_realtime_menu()
    )

# ============================================================
# 显示清理菜单
# ============================================================
async def show_cleanup_menu(bot_client, chat_id, user_config=None):
    """显示清理操作菜单"""
    if user_config is None:
        user_config = get_user_config(str(chat_id))
    
    cleanup_info = (
        "🗑️ **清理操作菜单**\n\n"
        f"当前采集频道: {len(user_config['channels_to_collect'])} 个\n"
        f"已采集消息: {sum(len(ch['messages']) for ch in user_config['channels_to_collect'].values())} 条\n\n"
        "⚠️ 请谨慎操作，部分操作不可恢复！"
    )
    
    await bot_client.send_message(
        chat_id,
        cleanup_info,
        buttons=Keyboards.get_cleanup_menu()
    )

# ============================================================
# 显示频道列表
# ============================================================
async def show_channel_list(bot_client, chat_id, user_config=None, page=0):
    """显示频道列表（分页）"""
    if user_config is None:
        user_config = get_user_config(str(chat_id))
    
    channels = user_config["channels_to_collect"]
    
    if not channels:
        await bot_client.send_message(
            chat_id,
            "📋 **采集频道列表**\n\n当前没有添加任何采集频道。\n请使用「添加采集频道」功能来添加频道。",
            buttons=Keyboards.get_back_button()
        )
        return
    
    # 计算分页信息
    page_size = 10
    total_pages = (len(channels) + page_size - 1) // page_size
    start_idx = page * page_size
    end_idx = min(start_idx + page_size, len(channels))
    
    # 构建列表消息
    list_message = f"📋 **采集频道列表**\n\n"
    list_message += f"第 {page + 1}/{total_pages} 页，共 {len(channels)} 个频道\n\n"
    
    # 显示当前页的频道
    for i, (channel_link, channel_data) in enumerate(list(channels.items())[start_idx:end_idx], start=1):
        display_name = channel_data.get("display_name", channel_link)
        msg_count = len(channel_data["messages"])
        limit = channel_data.get("limit", "无限制")
        
        # 状态图标
        if msg_count > 0:
            status = "✅"
        else:
            status = "⏳"
        
        list_message += f"{i}. {status} {display_name}\n"
        list_message += f"   消息: {msg_count} 条 | 限制: {limit}\n\n"
    
    # 获取分页按钮
    buttons = Keyboards.get_channel_list_buttons(channels, page)
    
    await bot_client.send_message(
        chat_id,
        list_message,
        buttons=buttons
    )

# ============================================================
# 显示帮助信息
# ============================================================
async def show_help(bot_client, chat_id):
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
    
    await bot_client.send_message(
        chat_id,
        help_message,
        buttons=Keyboards.get_back_button()
    )
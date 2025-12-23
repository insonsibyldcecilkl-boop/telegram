# handlers/channel_management_commands.py
from telethon import events
import asyncio
from shared import get_user_config, update_user_config
from config import save_config
from private_messaging import send_to_user_private, send_to_user_and_delete_command

# ============================================================
# /manage_channel 频道管理菜单
# ============================================================
async def manage_channel_menu(event, bot_client, user_client):
    """显示频道管理菜单"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    channels = user_config["channels_to_collect"]
    targets = user_config["target_channels"]
    
    if not channels:
        reply = await send_to_user_private(bot_client, user_private_id,
            "📋 当前没有采集频道\n"
            "使用 /pdcj <频道链接> 添加采集频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    message = "🎛️ **频道管理菜单**\n\n"
    message += f"📥 采集频道：{len(channels)} 个\n"
    message += f"🎯 目标频道：{len(targets)} 个\n\n"
    
    message += "📋 **采集频道列表**：\n"
    for i, (channel_link, channel_data) in enumerate(list(channels.items())[:5], 1):
        display_name = channel_data.get("display_name", channel_link)[:30]
        msg_count = len(channel_data["messages"])
        target_count = len(channel_data.get("target_channels", []))
        
        message += f"{i}. {display_name}\n"
        message += f"   消息：{msg_count} 条 | 目标：{target_count} 个\n"
    
    if len(channels) > 5:
        message += f"...等 {len(channels) - 5} 个频道\n\n"
    
    message += "🛠️ **管理命令**：\n"
    message += "• /channel_detail <索引> - 查看频道详情\n"
    message += "• /add_target_to <采集索引> <目标索引> - 添加目标\n"
    message += "• /set_realtime_target <采集索引> <目标索引> - 设置实时目标\n"
    message += "• /remove_target_from <采集索引> <目标索引> - 移除目标\n"
    message += "• /batch_set_targets <目标索引> - 批量设置目标\n"
    
    reply = await send_to_user_private(bot_client, user_private_id, message, user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /batch_set_targets 批量设置目标频道
# ============================================================
async def batch_set_targets(event, bot_client, user_client):
    """批量为所有采集频道设置相同的目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    target_input = event.pattern_match.group(1).strip()
    
    if not target_input:
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 请提供目标频道索引\n格式：/batch_set_targets <目标索引>\n"
            "使用 /list_targets 查看目标索引", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    if not target_input.isdigit():
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 目标频道索引必须是数字", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    target_index = int(target_input) - 1
    
    # 获取目标频道列表
    targets = user_config["target_channels"]
    
    if not targets:
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 请先添加目标频道\n使用 /add_target <频道链接> 添加", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    if target_index < 0 or target_index >= len(targets):
        reply = await send_to_user_private(bot_client, user_private_id,
            f"❌ 目标频道索引无效，有效范围：1-{len(targets)}", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    target_channel = targets[target_index]
    target_info = {
        "link": target_channel,
        "index": target_index
    }
    
    # 批量更新所有采集频道
    updated_channels = dict(user_config["channels_to_collect"])
    updated_count = 0
    
    for channel_link, channel_data in updated_channels.items():
        # 清除现有的目标频道，添加新的目标频道
        channel_data["target_channels"] = [target_info]
        channel_data["realtime_target"] = target_info
        updated_count += 1
    
    update_user_config(user_config_id, channels_to_collect=updated_channels)
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id,
        f"✅ 批量设置目标完成\n"
        f"🎯 目标频道：{target_channel}\n"
        f"📥 已更新：{updated_count} 个采集频道\n"
        f"📡 所有采集频道将转发到此目标频道", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /remove_target_from 从采集频道移除目标频道
# ============================================================
async def remove_target_from_channel(event, bot_client, user_client):
    """从采集频道移除指定的目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    full_input = event.pattern_match.group(1).strip()
    parts = full_input.split()
    
    if len(parts) < 2:
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 请提供参数。格式：/remove_target_from <采集频道索引> <目标频道索引>\n"
            "使用 /channel_detail <索引> 查看目标频道索引", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    collect_index = parts[0]
    target_index = parts[1]
    
    if not collect_index.isdigit():
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 采集频道索引必须是数字", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    if not target_index.isdigit():
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 目标频道索引必须是数字", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    collect_index = int(collect_index) - 1
    target_index = int(target_index) - 1
    
    # 获取采集频道列表
    channels_list = list(user_config["channels_to_collect"].items())
    
    if collect_index < 0 or collect_index >= len(channels_list):
        reply = await send_to_user_private(bot_client, user_private_id,
            f"❌ 采集频道索引无效，有效范围：1-{len(channels_list)}", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取采集频道信息
    channel_link, channel_data = channels_list[collect_index]
    
    # 获取目标频道列表
    target_channels = channel_data.get("target_channels", [])
    
    if not target_channels:
        reply = await send_to_user_private(bot_client, user_private_id,
            f"❌ 该采集频道没有设置目标频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    if target_index < 0 or target_index >= len(target_channels):
        reply = await send_to_user_private(bot_client, user_private_id,
            f"❌ 目标频道索引无效，有效范围：1-{len(target_channels)}", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 移除目标频道
    removed_target = target_channels[target_index]
    target_channels.pop(target_index)
    
    # 更新索引
    for i, target in enumerate(target_channels):
        target["index"] = i
    
    # 如果移除了实时转发目标，清除实时转发目标
    if channel_data.get("realtime_target") and channel_data["realtime_target"]["index"] == target_index:
        channel_data["realtime_target"] = None
    
    # 更新配置
    updated_channels = dict(user_config["channels_to_collect"])
    updated_channels[channel_link] = channel_data
    update_user_config(user_config_id, channels_to_collect=updated_channels)
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id,
        f"✅ 已从采集频道移除目标\n"
        f"📥 采集频道：{channel_data.get('display_name', channel_link)}\n"
        f"🗑️ 移除目标：{removed_target['link']}\n"
        f"📊 剩余目标：{len(target_channels)} 个", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply
# handlers/target_commands.py
from telethon import events
import asyncio
from shared import get_user_config, update_user_config
from config import save_config
from private_messaging import send_to_user_private, send_to_user_and_delete_command

# ============================================================
# /add_target 添加目标频道
# ============================================================
async def add_target_channel(event, bot_client, user_client):
    """添加目标频道（消息要转发到的群组）"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    target_link = event.pattern_match.group(1).strip()
    
    if not target_link:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供目标频道链接。格式：/add_target <频道链接>", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 验证频道链接格式
    if not (target_link.startswith("https://t.me/") or target_link.startswith("t.me/") or target_link.startswith("@") or target_link.isdigit() or target_link.startswith("-100")):
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供有效的频道链接或用户名。格式可以是：\n"
            "- https://t.me/username\n"
            "- t.me/username\n"
            "- @username\n"
            "- 频道ID\n"
            "- 群组ID（如 -100xxxxxxxxxx）", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 检查是否已经存在
    if target_link in user_config["target_channels"]:
        reply = await send_to_user_private(bot_client, user_private_id, 
            f"⚠️ 目标频道已在列表中：{target_link}", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 添加到目标频道列表
    updated_targets = user_config["target_channels"] + [target_link]
    update_user_config(user_config_id, target_channels=updated_targets)
    
    # 保存配置
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        f"✅ 已添加目标频道：{target_link}\n"
        f"📋 当前共有 {len(updated_targets)} 个目标频道", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /list_targets 查看目标频道列表
# ============================================================
async def list_target_channels(event, bot_client, user_client):
    """查看已添加的目标频道列表"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    targets = user_config["target_channels"]
    
    if not targets:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📋 当前没有添加任何目标频道\n"
            "使用 /add_target <频道链接> 添加目标频道", user_client, 30)
    else:
        message = f"📋 **您的目标频道列表**\n\n"
        message += f"共 {len(targets)} 个目标频道：\n\n"
        
        for i, target_link in enumerate(targets, 1):
            message += f"{i}. {target_link}\n"
        
        message += f"\n💡 使用 /remove_target <索引> 移除目标频道"
        
        reply = await send_to_user_private(bot_client, user_private_id, message, user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /remove_target 移除目标频道
# ============================================================
async def remove_target_channel(event, bot_client, user_client):
    """移除目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    target_input = event.pattern_match.group(1).strip()
    
    if not target_input:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供要移除的目标频道索引。格式：/remove_target <索引>\n"
            "使用 /list_targets 查看索引", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    targets = user_config["target_channels"]
    
    if not targets:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📋 当前没有添加任何目标频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 尝试通过索引移除
    if target_input.isdigit():
        index = int(target_input) - 1
        if 0 <= index < len(targets):
            removed_target = targets[index]
            updated_targets = [t for i, t in enumerate(targets) if i != index]
            update_user_config(user_config_id, target_channels=updated_targets)
            
            # 保存配置
            save_config({})
            
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"✅ 已移除目标频道：{removed_target}\n"
                f"📋 剩余 {len(updated_targets)} 个目标频道", user_client, 30)
        else:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"❌ 索引 {target_input} 无效，有效范围：1-{len(targets)}", user_client, 30)
    else:
        # 尝试通过链接匹配移除
        matching_targets = [t for t in targets if target_input in t]
        
        if not matching_targets:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"❌ 未找到匹配的目标频道：{target_input}", user_client, 30)
        elif len(matching_targets) == 1:
            removed_target = matching_targets[0]
            updated_targets = [t for t in targets if t != removed_target]
            update_user_config(user_config_id, target_channels=updated_targets)
            
            # 保存配置
            save_config({})
            
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"✅ 已移除目标频道：{removed_target}\n"
                f"📋 剩余 {len(updated_targets)} 个目标频道", user_client, 30)
        else:
            message = f"🔍 **找到多个匹配的目标频道：**\n\n"
            for i, target in enumerate(matching_targets, 1):
                message += f"{i}. {target}\n"
            
            message += f"\n💡 请使用索引移除：/remove_target <索引>"
            
            reply = await send_to_user_private(bot_client, user_private_id, message, user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /clear_targets 清空所有目标频道
# ============================================================
async def clear_all_targets(event, bot_client, user_client):
    """清空所有目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    targets = user_config["target_channels"]
    
    if not targets:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📋 当前没有添加任何目标频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 清空目标频道列表
    update_user_config(user_config_id, target_channels=[])
    
    # 保存配置
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        f"✅ 已清空所有目标频道\n"
        f"🗑️ 共移除 {len(targets)} 个目标频道", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /set_main_target 设置主要目标频道
# ============================================================
async def set_main_target_channel(event, bot_client, user_client):
    """设置主要目标频道（用于实时采集转发）"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    target_input = event.pattern_match.group(1).strip()
    
    if not target_input:
        # 显示当前主要目标频道
        if user_config["active_target_channels"]:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"📌 当前主要目标频道已设置为：{user_config['active_target_channels']}", user_client, 30)
        else:
            reply = await send_to_user_private(bot_client, user_private_id, 
                "📌 当前未设置主要目标频道\n"
                "格式：/set_main_target <索引或链接>", user_client, 30)
        
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    targets = user_config["target_channels"]
    
    if not targets:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📋 请先添加目标频道\n"
            "使用 /add_target <频道链接> 添加目标频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 尝试通过索引设置
    if target_input.isdigit():
        index = int(target_input) - 1
        if 0 <= index < len(targets):
            main_target = targets[index]
            update_user_config(user_config_id, active_target_channels=main_target)
            
            # 保存配置
            save_config({})
            
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"✅ 已设置主要目标频道为：{main_target}\n"
                f"📡 实时采集将转发到此频道", user_client, 30)
        else:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"❌ 索引 {target_input} 无效，有效范围：1-{len(targets)}", user_client, 30)
    else:
        # 尝试通过链接匹配设置
        matching_targets = [t for t in targets if target_input in t]
        
        if not matching_targets:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"❌ 未找到匹配的目标频道：{target_input}", user_client, 30)
        elif len(matching_targets) == 1:
            main_target = matching_targets[0]
            update_user_config(user_config_id, active_target_channels=main_target)
            
            # 保存配置
            save_config({})
            
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"✅ 已设置主要目标频道为：{main_target}\n"
                f"📡 实时采集将转发到此频道", user_client, 30)
        else:
            message = f"🔍 **找到多个匹配的目标频道：**\n\n"
            for i, target in enumerate(matching_targets, 1):
                message += f"{i}. {target}\n"
            
            message += f"\n💡 请使用索引设置：/set_main_target <索引>"
            
            reply = await send_to_user_private(bot_client, user_private_id, message, user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply
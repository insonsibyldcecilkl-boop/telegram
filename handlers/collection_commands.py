from telethon import events
import asyncio
import sys
import os

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from shared import get_user_config, update_user_config
from config import load_progress, save_progress, save_config
from utils import delete_messages_after_delay
from tasks import fetch_channel_history, schedule_forward
from private_messaging import send_to_user_private, send_to_user_and_delete_command

# ============================================================
# /pdcj 添加要采集的频道
# ============================================================
async def add_collect_channel(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    full_input = event.pattern_match.group(1).strip()
    parts = full_input.split()
    
    if not parts:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供频道链接。格式：/pdcj <源频道链接> [目标频道索引] [限制数量]\n"
            "例如：/pdcj https://t.me/source_channel\n"
            "例如：/pdcj https://t.me/source_channel 1 100\n"
            "使用 /list_targets 查看目标频道索引", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    collect_link = parts[0]
    target_index = None
    limit = None
    
    # 解析参数
    if len(parts) > 1:
        # 检查第二个参数是目标频道索引还是限制数量
        if parts[1].isdigit():
            # 检查是否有目标频道列表
            if user_config["target_channels"]:
                # 可能是目标频道索引
                possible_target_index = int(parts[1]) - 1
                if 0 <= possible_target_index < len(user_config["target_channels"]):
                    target_index = possible_target_index
                    
                    # 如果有第三个参数，可能是限制数量
                    if len(parts) > 2 and parts[2].isdigit():
                        limit = int(parts[2])
                else:
                    # 可能是限制数量
                    limit = int(parts[1])
            else:
                # 没有目标频道列表，可能是限制数量
                limit = int(parts[1])
    
    # 验证频道链接格式
    if not (collect_link.startswith("https://t.me/") or collect_link.startswith("t.me/") or 
            collect_link.startswith("@") or collect_link.isdigit() or collect_link.startswith("-100")):
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供有效的频道链接或用户名。格式可以是：\n"
            "- https://t.me/username\n"
            "- t.me/username\n"
            "- @username\n"
            "- 频道ID\n"
            "- 群组ID（如 -100xxxxxxxxxx）", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    if collect_link in user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "⚠️ 该频道已在您的采集列表。", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取目标频道信息
    target_channel_info = None
    if target_index is not None:
        target_channel = user_config["target_channels"][target_index]
        target_channel_info = {
            "link": target_channel,
            "index": target_index
        }
    else:
        # 如果没有指定目标频道，使用当前群组
        target_channel_info = {
            "link": str(event.chat_id),
            "index": -1  # 表示当前群组
        }
    
    # 更新用户的频道列表
    updated_channels = dict(user_config["channels_to_collect"])
    updated_channels[collect_link] = {
        "messages": [],
        "limit": limit,
        "display_name": collect_link,
        "target_channels": [target_channel_info] if target_channel_info else [],
        "realtime_target": target_channel_info  # 用于实时转发的目标频道
    }
    
    update_user_config(user_config_id, channels_to_collect=updated_channels)
    save_config({})
    
    # 构建回复消息
    reply_parts = [f"✅ 已添加到您的采集列表：{collect_link}"]
    
    if target_channel_info:
        target_text = "当前群组" if target_channel_info["index"] == -1 else f"目标频道 {target_channel_info['link']}"
        reply_parts.append(f"📤 转发到：{target_text}")
    
    if limit is None:
        reply_parts.append("🔢 限制：无限制（采集全部消息）")
    else:
        reply_parts.append(f"🔢 限制：最多采集 {limit} 条消息")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(reply_parts), user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：为采集频道添加目标频道
# ============================================================
async def add_target_to_collect_channel(event, bot_client, user_client):
    """为已添加的采集频道设置目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    full_input = event.pattern_match.group(1).strip()
    parts = full_input.split()
    
    if len(parts) < 2:
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 请提供参数。格式：/add_target_to <采集频道索引> <目标频道索引>\n"
            "使用 /pdls 查看采集频道索引\n"
            "使用 /list_targets 查看目标频道索引", user_client, 30)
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
    
    # 获取采集频道信息
    channel_link, channel_data = channels_list[collect_index]
    target_channel = targets[target_index]
    
    # 更新目标频道配置
    channel_data["target_channels"].append({
        "link": target_channel,
        "index": target_index
    })
    channel_data["realtime_target"] = {
        "link": target_channel,
        "index": target_index
    }
    
    # 更新配置
    updated_channels = dict(user_config["channels_to_collect"])
    updated_channels[channel_link] = channel_data
    update_user_config(user_config_id, channels_to_collect=updated_channels)
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id,
        f"✅ 已为采集频道设置目标\n"
        f"📥 采集频道：{channel_data.get('display_name', channel_link)}\n"
        f"📤 目标频道：{target_channel}\n"
        f"📊 实时转发将发送到此目标频道", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：查看采集频道详情（包括目标频道）
# ============================================================
async def show_channel_detail(event, bot_client, user_client):
    """显示采集频道详情，包括目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    channel_input = event.pattern_match.group(1).strip()
    
    if not channel_input:
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 请提供采集频道索引或名称\n格式：/channel_detail <索引或名称>", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    channels = user_config["channels_to_collect"]
    
    if not channels:
        reply = await send_to_user_private(bot_client, user_private_id,
            "📋 当前没有采集频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    channel_data = None
    channel_link = None
    
    # 尝试通过索引获取
    if channel_input.isdigit():
        index = int(channel_input) - 1
        channels_list = list(channels.items())
        
        if 0 <= index < len(channels_list):
            channel_link, channel_data = channels_list[index]
    
    # 如果索引无效，尝试通过名称匹配
    if not channel_data:
        matching_channels = []
        
        for link, data in channels.items():
            display_name = data.get("display_name", link)
            
            if (channel_input.lower() in link.lower() or 
                channel_input.lower() in display_name.lower()):
                matching_channels.append((link, data))
        
        if len(matching_channels) == 1:
            channel_link, channel_data = matching_channels[0]
        elif len(matching_channels) > 1:
            message = "🔍 找到多个匹配的频道：\n\n"
            for i, (link, data) in enumerate(matching_channels, 1):
                display_name = data.get("display_name", link)
                message += f"{i}. {display_name}\n"
            
            message += "\n请使用索引指定：/channel_detail <索引>"
            
            reply = await send_to_user_private(bot_client, user_private_id, message, user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return reply
    
    if not channel_data:
        reply = await send_to_user_private(bot_client, user_private_id,
            f"❌ 未找到采集频道：{channel_input}", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 构建详情信息
    display_name = channel_data.get("display_name", channel_link)
    msg_count = len(channel_data["messages"])
    limit = channel_data.get("limit", "无限制")
    target_channels = channel_data.get("target_channels", [])
    realtime_target = channel_data.get("realtime_target")
    
    message = f"📊 **采集频道详情**\n\n"
    message += f"📝 名称：{display_name}\n"
    message += f"🔗 链接：{channel_link}\n"
    message += f"📊 消息数：{msg_count} 条\n"
    message += f"🔢 限制：{limit}\n"
    
    # 目标频道信息
    if target_channels:
        message += f"\n🎯 **目标频道**：\n"
        for i, target in enumerate(target_channels, 1):
            message += f"{i}. {target['link']}\n"
    else:
        message += f"\n🎯 **目标频道**：未设置（默认转发到当前群组）\n"
    
    # 实时转发目标
    if realtime_target:
        message += f"\n📡 **实时转发目标**：{realtime_target['link']}\n"
    
    message += f"\n💡 **操作指令**：\n"
    message += f"• /add_target_to {list(channels.keys()).index(channel_link) + 1} <目标索引> - 添加目标频道\n"
    message += f"• /set_realtime_target {list(channels.keys()).index(channel_link) + 1} <目标索引> - 设置实时转发目标\n"
    message += f"• /remove_target_from {list(channels.keys()).index(channel_link) + 1} <目标索引> - 移除目标频道"
    
    reply = await send_to_user_private(bot_client, user_private_id, message, user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /cjls 启动采集 + 转发
# ============================================================
async def start_collect(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    if not user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "❌ 请先使用 /pdcj <频道链接> 添加采集频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
        # 更新活跃状态为True
        update_user_config(user_config_id, active_target_channels=True)
        save_config({})  # 保存配置
    
        # 重新获取用户配置，确保拿到最新的active_target_channels
        user_config = get_user_config(user_config_id)
    
        reply1 = await send_to_user_private(bot_client, user_private_id, "🔄 开始采集频道历史消息...", user_client, 30)
    
    # 检查采集频道是否设置了目标频道
    channels_without_targets = []
    channels_with_targets = []
    
    for channel_link, channel_data in user_config["channels_to_collect"].items():
        display_name = channel_data.get("display_name", channel_link)
        target_channels = channel_data.get("target_channels", [])
        
        if not target_channels:
            channels_without_targets.append(display_name)
        else:
            channels_with_targets.append((display_name, target_channels))
    
    # 如果没有设置任何目标频道，提示用户先设置
    if not channels_with_targets:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ **无法启动转发：没有设置目标频道**\n\n"
            "所有采集频道都没有设置目标频道，请先为采集频道设置目标频道。\n\n"
            "📝 **如何设置目标频道：**\n"
            "1. 在频道列表中点击 🎯 按钮\n"
            "2. 选择目标频道\n"
            "3. 或者使用命令：`/add_target_to <采集索引> <目标索引>`\n\n"
            "📋 **当前采集频道：**\n" + 
            "\n".join([f"• {name}" for name in channels_without_targets[:10]]) +
            (f"\n...等 {len(channels_without_targets) - 10} 个频道" if len(channels_without_targets) > 10 else ""),
            user_client, 30
        )
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 如果有部分频道没有设置目标频道，询问用户是否继续
    if channels_without_targets:
        warning_msg = [
            "⚠️ **部分采集频道没有设置目标频道**\n\n",
            "以下采集频道没有设置目标频道，将不会被转发：\n"
        ]
        
        for i, name in enumerate(channels_without_targets[:5], 1):
            warning_msg.append(f"{i}. {name}")
        
        if len(channels_without_targets) > 5:
            warning_msg.append(f"...等 {len(channels_without_targets) - 5} 个频道")
        
        warning_msg.append(f"\n📤 **将转发以下频道的消息 ({len(channels_with_targets)} 个频道)：**")
        
        for i, (name, targets) in enumerate(channels_with_targets[:3], 1):
            target_names = ", ".join([t.get('link', '未知')[:20] + "..." for t in targets[:2]])
            if len(targets) > 2:
                target_names += f" 等 {len(targets) - 2} 个目标"
            warning_msg.append(f"{i}. {name} → {target_names}")
        
        if len(channels_with_targets) > 3:
            warning_msg.append(f"...等 {len(channels_with_targets) - 3} 个频道")
        
        warning_msg.append("\n🔘 **是否继续？**")
        warning_msg.append("✅ 点击「确认继续」只转发已设置目标的频道")
        warning_msg.append("❌ 点击「取消」返回设置目标频道")
        
        try:
            # 发送确认消息
            confirm_msg = await bot_client.send_message(
                user_private_id,
                "\n".join(warning_msg),
                buttons=[
                    [
                        Button.inline("✅ 确认继续", b"confirm_start_without_targets"),
                        Button.inline("❌ 取消", b"main_menu")
                    ]
                ]
            )
            
            # 存储用户状态，等待确认
            user_states[user_id] = {
                "state": "waiting_for_start_confirmation",
                "channels_with_targets": channels_with_targets,
                "channels_without_targets": channels_without_targets,
                "confirm_msg_id": confirm_msg.id
            }
            
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return None
            
        except Exception as e:
            print(f"[ERROR] 发送确认消息失败: {e}")
            # 如果发送失败，直接继续
            pass
    else:
        # 所有频道都有目标，直接继续
        pass
    
    # 更新配置
    update_user_config(user_config_id, active_target_channels=True)
    save_config({})  # 保存配置
    
    # 开始采集和转发流程
    await start_collect_process(bot_client, user_client, user_private_id, user_config_id, user_config)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return None

# 新增：启动采集转发的实际处理函数
async def start_collect_process(bot_client, user_client, user_private_id, user_config_id, user_config):
    """启动采集转发的实际处理"""
    try:
        reply1 = await send_to_user_private(bot_client, user_private_id, "🔄 开始采集频道历史消息...", user_client, 30)
        
        success_count = 0
        fail_count = 0
        fail_channels = []
        
        # 只采集设置了目标频道的频道
        channels_to_process = []
        for channel_link, channel_data in user_config["channels_to_collect"].items():
            if channel_data.get("target_channels"):
                channels_to_process.append(channel_link)
        
        for channel_link in channels_to_process:
            try:
                print(f"[开始采集] 用户 {user_config_id} - {channel_link}")
                success = await fetch_channel_history(channel_link, user_client, user_config["channels_to_collect"])
                if success:
                    success_count += 1
                else:
                    fail_count += 1
                    fail_channels.append(channel_link)
            except Exception as e:
                print(f"[ERROR] 采集 {channel_link} 失败: {e}")
                fail_count += 1
                fail_channels.append(channel_link)
        
        # 更新采集后的频道列表
        update_user_config(user_config_id, channels_to_collect=user_config["channels_to_collect"])
        
        status_msg = f"采集完成！\n✅ 成功: {success_count} 个频道\n"
        if fail_count > 0:
            status_msg += f"❌ 失败: {fail_count} 个频道\n"
            for channel in fail_channels[:5]:
                status_msg += f"  - {channel}\n"
            if len(fail_channels) > 5:
                status_msg += f"  等 {len(fail_channels) - 5} 个频道\n"
        
        reply2 = await send_to_user_private(bot_client, user_private_id, status_msg, user_client, 30)
        
        if success_count > 0:
            reply3 = await send_to_user_private(bot_client, user_private_id, f"🔄 开始转发消息到目标群组", user_client, 30)
            
            # 启动转发任务
            asyncio.create_task(schedule_forward(
                int(user_config_id), 
                user_client, 
                bot_client, 
                user_config["channels_to_collect"], 
                user_config["active_target_channels"],
                user_config["global_additional_text"], 
                user_config["filter_buttons"], 
                user_config["filter_links"], 
                user_config["realtime_collecting_config"],
                user_private_id  # 传递用户私聊ID用于发送通知
            ))
        else:
            reply4 = await send_to_user_private(bot_client, user_private_id, "❌ 没有成功采集任何频道的消息，无法开始转发", user_client, 30)
        
    except Exception as e:
        print(f"[ERROR] 启动采集转发过程失败: {e}")
        await send_to_user_private(bot_client, user_private_id, f"❌ 启动采集转发失败: {str(e)[:200]}", user_client, 30)

# ============================================================
# /pdcj_clear 清空采集列表
# ============================================================
async def clear_all_channels(event, bot_client, user_client):
    """清空所有采集频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    if not user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "📋 采集列表已经是空的", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 记录要删除的频道数量
    channel_count = len(user_config["channels_to_collect"])
    
    # 构建确认消息
    confirm_msg = ["⚠️ **确认清空采集列表**"]
    confirm_msg.append(f"此操作将清空所有 {channel_count} 个采集频道：")
    
    # 显示部分频道名称
    for i, (channel_link, channel_data) in enumerate(list(user_config["channels_to_collect"].items())[:5], 1):
        display_name = channel_data.get("display_name", channel_link)
        msg_count = len(channel_data["messages"])
        confirm_msg.append(f"{i}. {display_name} ({msg_count} 条消息)")
    
    if channel_count > 5:
        confirm_msg.append(f"......等 {channel_count - 5} 个频道")
    
    confirm_msg.append("\n📝 **注意:**")
    confirm_msg.append("✅ 所有频道的采集列表将被清空")
    confirm_msg.append("✅ 所有群组的转发进度将被保留")
    confirm_msg.append("✅ 频道消息数据将被清除，但配置保留")
    confirm_msg.append("✅ 可以重新采集消息")
    
    confirm_msg.append("\n回复 **/pdcj_confirm_clear** 确认清空")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(confirm_msg), user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /pdcj_confirm_clear 确认清空采集列表 - 修复版（同时删除进度）
# ============================================================
async def confirm_clear_all_channels(event, bot_client, user_client):
    """确认清空所有采集频道，同时删除所有相关进度"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    if not user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "📋 采集列表已经是空的", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 记录要删除的频道信息
    channel_count = len(user_config["channels_to_collect"])
    cleared_channels = []
    
    # 先记录频道信息（用于显示）
    for channel_link, channel_data in user_config["channels_to_collect"].items():
        display_name = channel_data.get("display_name", channel_link)
        msg_count = len(channel_data["messages"])
        cleared_channels.append({
            "link": channel_link,
            "name": display_name,
            "msg_count": msg_count,
            "limit": channel_data.get("limit")
        })
    
    # 关键修复：不仅要清空消息，还要从所有相关配置中删除
    # 1. 从所有群组的转发进度中删除这些频道
    saved_progress = load_progress()
    
    # 记录哪些群组的进度被删除了
    cleared_chat_ids = []
    
    # 遍历所有群组的进度，删除这些频道的进度
    for chat_id_str in list(saved_progress.keys()):
        if not chat_id_str.isdigit():  # 跳过计数标记
            continue
            
        chat_id = int(chat_id_str)
        channel_indices = saved_progress.get(chat_id_str, {})
        
        # 记录删除前有多少个频道的进度
        before_count = len(channel_indices)
        
        # 删除所有频道的进度
        for channel_info in cleared_channels:
            if channel_info["link"] in channel_indices:
                del channel_indices[channel_info["link"]]
        
        # 如果删除了任何进度，标记这个群组
        if len(channel_indices) < before_count:
            cleared_chat_ids.append(chat_id_str)
        
        # 更新群组进度
        if channel_indices:
            saved_progress[chat_id_str] = channel_indices
        else:
            # 如果频道索引为空，删除整个群组的进度
            saved_progress.pop(chat_id_str, None)
            # 同时删除计数
            count_key = f"{chat_id_str}_count"
            if count_key in saved_progress:
                saved_progress.pop(count_key, None)
    
    save_progress(saved_progress)
    
    # 2. 停止所有相关的转发任务
    for channel_info in cleared_channels:
        # 检查是否有活跃的转发任务在使用这个频道
        from shared import active_target_channels
        for chat_id, is_active in list(active_target_channels.items()):
            if is_active:
                # 如果有活跃任务，停止它
                active_target_channels[chat_id] = False
                
                # 发送通知到用户私聊
                try:
                    stop_msg = await bot_client.send_message(
                        user_private_id,
                        f"🔄 由于频道 {channel_info['name']} 被删除，已停止当前转发任务\n"
                        f"请重新使用 /cjls 启动转发（将跳过已删除的频道）"
                    )
                    # 30秒后删除通知
                    asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, stop_msg, 30))
                except Exception as e:
                    print(f"[WARN] 无法发送停止通知到用户 {user_private_id}: {e}")
    
    # 3. 清空采集列表（完全删除频道，不仅仅是消息）
    update_user_config(user_config_id, channels_to_collect={})
    
    # 4. 更新配置保存
    save_config({})
    
    # 构建结果消息
    result_msg = [f"✅ **已完全删除采集列表**"]
    result_msg.append(f"已删除 {channel_count} 个频道的所有数据")
    
    result_msg.append("\n📝 **删除内容包括:**")
    result_msg.append("✅ 所有频道的消息列表")
    result_msg.append("✅ 所有频道的配置信息")
    result_msg.append("✅ 所有群组的转发进度")
    result_msg.append("✅ 所有相关的转发任务")
    
    # 显示受影响的群组
    if cleared_chat_ids:
        result_msg.append(f"\n📋 **受影响群组进度已清理 ({len(cleared_chat_ids)} 个):**")
        for i, chat_id in enumerate(cleared_chat_ids[:3], 1):
            result_msg.append(f"{i}. 群组 {chat_id}")
        
        if len(cleared_chat_ids) > 3:
            result_msg.append(f"......等 {len(cleared_chat_ids) - 3} 个群组")
    else:
        result_msg.append(f"\n📋 **受影响群组:** 无（没有相关的转发进度）")
    
    result_msg.append("\n📋 **已删除的频道:**")
    for i, channel in enumerate(cleared_channels[:5], 1):
        if channel["msg_count"] > 0:
            result_msg.append(f"{i}. {channel['name']} (删除 {channel['msg_count']} 条消息)")
        else:
            result_msg.append(f"{i}. {channel['name']} (无消息)")
    
    if channel_count > 5:
        result_msg.append(f"......等 {channel_count - 5} 个频道")
    
    result_msg.append("\n💡 **后续操作:**")
    result_msg.append("1. 采集列表现在为空")
    result_msg.append("2. 使用 /pdcj <频道链接> 添加新的采集频道")
    result_msg.append("3. 使用 /cjls 开始新的采集转发任务")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(result_msg), user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /pdcj_remove 移除指定采集频道（直接删除版本）
# ============================================================
async def remove_specific_channel_direct(event, bot_client, user_client):
    """从全局采集列表中删除指定频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    channel_identifier = event.pattern_match.group(1).strip()
    
    if not user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "📋 采集列表是空的", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取当前采集列表的索引
    channel_list = list(user_config["channels_to_collect"].items())
    
    # 尝试通过索引删除
    if channel_identifier.isdigit():
        index = int(channel_identifier) - 1
        if 0 <= index < len(channel_list):
            channel_link, channel_data = channel_list[index]
            display_name = channel_data.get("display_name", channel_link)
            msg_count = len(channel_data["messages"])
            
            # 从采集列表中删除
            updated_channels = dict(user_config["channels_to_collect"])
            del updated_channels[channel_link]
            
            update_user_config(user_config_id, channels_to_collect=updated_channels)
            
            # 从所有群组的进度中删除该频道的进度
            saved_progress = load_progress()
            for chat_id in list(saved_progress.keys()):
                if chat_id.isdigit():  # 确保是群组ID
                    channel_indices = saved_progress.get(chat_id, {})
                    if channel_link in channel_indices:
                        del channel_indices[channel_link]
                        saved_progress[chat_id] = channel_indices
            
            save_progress(saved_progress)
            
            # 更新配置
            save_config({})
            
            result_msg = [f"✅ **已删除采集频道**"]
            result_msg.append(f"**频道名称:** {display_name}")
            result_msg.append(f"**删除消息:** {msg_count} 条")
            result_msg.append(f"**剩余频道:** {len(updated_channels)} 个")
            
            reply = await send_to_user_private(bot_client, user_private_id, "\n".join(result_msg), user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        else:
            reply = await send_to_user_private(bot_client, user_private_id, f"❌ 索引 {channel_identifier} 无效\n使用 /pdls 查看有效索引", user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    else:
        # 尝试通过名称或链接匹配
        matching_channels = []
        
        for channel_link, channel_data in channel_list:
            display_name = channel_data.get("display_name", channel_link)
            
            # 检查是否匹配
            if (channel_identifier.lower() in channel_link.lower() or 
                channel_identifier.lower() in display_name.lower()):
                matching_channels.append({
                    "link": channel_link,
                    "name": display_name,
                    "data": channel_data
                })
        
        if not matching_channels:
            reply = await send_to_user_private(bot_client, user_private_id, f"❌ 未找到匹配的频道: {channel_identifier}", user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        elif len(matching_channels) == 1:
            # 只有一个匹配，直接删除
            channel_info = matching_channels[0]
            channel_link = channel_info["link"]
            display_name = channel_info["name"]
            channel_data = channel_info["data"]
            msg_count = len(channel_data["messages"])
            
            # 从采集列表中删除
            updated_channels = dict(user_config["channels_to_collect"])
            del updated_channels[channel_link]
            
            update_user_config(user_config_id, channels_to_collect=updated_channels)
            
            # 从所有群组的进度中删除该频道的进度
            saved_progress = load_progress()
            for chat_id in list(saved_progress.keys()):
                if chat_id.isdigit():  # 确保是群组ID
                    channel_indices = saved_progress.get(chat_id, {})
                    if channel_link in channel_indices:
                        del channel_indices[channel_link]
                        saved_progress[chat_id] = channel_indices
            
            save_progress(saved_progress)
            
            # 更新配置
            save_config({})
            
            result_msg = [f"✅ **已删除采集频道**"]
            result_msg.append(f"**频道名称:** {display_name}")
            result_msg.append(f"**删除消息:** {msg_count} 条")
            result_msg.append(f"**剩余频道:** {len(updated_channels)} 个")
            
            reply = await send_to_user_private(bot_client, user_private_id, "\n".join(result_msg), user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        else:
            # 多个匹配，显示列表让用户选择索引
            confirm_msg = [f"🔍 **找到多个匹配的频道:**"]
            confirm_msg.append(f"搜索: `{channel_identifier}`")
            confirm_msg.append(f"匹配到 {len(matching_channels)} 个频道:")
            
            for i, channel_info in enumerate(matching_channels, 1):
                msg_count = len(channel_info["data"]["messages"])
                confirm_msg.append(f"{i}. {channel_info['name']} ({msg_count} 条消息)")
            
            confirm_msg.append("\n📝 **请使用索引删除:**")
            confirm_msg.append("例如: `/pdcj_remove 1`")
            
            reply = await send_to_user_private(bot_client, user_private_id, "\n".join(confirm_msg), user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /delcj 删除已完成转发的频道
# ============================================================
async def check_completed_channels(event, bot_client, user_client):
    """检查当前群组中已经完成转发的采集频道"""
    target_chat_id = event.chat_id
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(target_chat_id)
    user_config = get_user_config(user_config_id)
    
    if not user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "📋 采集列表为空", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 加载当前群组的转发进度
    saved_progress = load_progress()
    channel_indices = saved_progress.get(str(target_chat_id), {})
    
    completed_channels = []
    in_progress_channels = []
    not_started_channels = []
    
    # 检查每个频道的转发进度
    for channel_link, channel_data in user_config["channels_to_collect"].items():
        total_messages = len(channel_data["messages"])
        current_index = channel_indices.get(channel_link, 0)
        display_name = channel_data.get("display_name", channel_link)
        
        if total_messages == 0:
            # 未采集消息
            not_started_channels.append({
                "name": display_name,
                "link": channel_link
            })
        elif current_index >= total_messages:
            # 已完成转发
            completed_channels.append({
                "name": display_name,
                "link": channel_link,
                "total": total_messages,
                "progress": current_index
            })
        else:
            # 转发中
            in_progress_channels.append({
                "name": display_name,
                "link": channel_link,
                "total": total_messages,
                "progress": current_index
            })
    
    # 构建状态消息
    status_msg = ["📊 **当前群组采集频道状态:**"]
    
    if completed_channels:
        status_msg.append(f"\n✅ **已完成转发 ({len(completed_channels)} 个):**")
        for i, channel in enumerate(completed_channels[:5], 1):
            status_msg.append(f"{i}. {channel['name']} (已转发 {channel['progress']} 条)")
        
        if len(completed_channels) > 5:
            status_msg.append(f"......等 {len(completed_channels) - 5} 个频道")
        
        status_msg.append(f"\n使用 **/delcj_confirm** 删除这些频道的进度")
    
    if in_progress_channels:
        status_msg.append(f"\n🔄 **转发中 ({len(in_progress_channels)} 个):**")
        for i, channel in enumerate(in_progress_channels[:3], 1):
            percentage = (channel['progress'] / channel['total'] * 100) if channel['total'] > 0 else 0
            status_msg.append(f"{i}. {channel['name']} ({channel['progress']}/{channel['total']} - {percentage:.1f}%)")
    
    if not_started_channels:
        status_msg.append(f"\n⏳ **未开始 ({len(not_started_channels)} 个):**")
        for i, channel in enumerate(not_started_channels[:3], 1):
            status_msg.append(f"{i}. {channel['name']}")
    
    if not completed_channels:
        status_msg.append("\nℹ️ 没有找到已完成转发的频道")
    
    status_msg.append("\n📝 **说明:**")
    status_msg.append("✅ 已完成: 已转发所有消息")
    status_msg.append("🔄 转发中: 正在转发，尚未完成")
    status_msg.append("⏳ 未开始: 还未开始转发")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(status_msg), user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /delcj_confirm 确认删除已完成转发的频道
# ============================================================
async def confirm_delete_completed_channels(event, bot_client, user_client):
    """删除当前群组中已完成转发的频道进度"""
    target_chat_id = event.chat_id
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(target_chat_id)
    user_config = get_user_config(user_config_id)
    
    if not user_config["channels_to_collect"]:
        reply = await send_to_user_private(bot_client, user_private_id, "📋 采集列表为空", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 加载当前群组的转发进度
    saved_progress = load_progress()
    channel_indices = saved_progress.get(str(target_chat_id), {})
    
    # 找出当前群组已完成转发的频道
    completed_channels = []
    
    for channel_link, channel_data in user_config["channels_to_collect"].items():
        total_messages = len(channel_data["messages"])
        current_index = channel_indices.get(channel_link, 0)
        
        if total_messages > 0 and current_index >= total_messages:
            completed_channels.append({
                "link": channel_link,
                "name": channel_data.get("display_name", channel_link),
                "total": total_messages,
                "progress": current_index
            })
    
    if not completed_channels:
        reply = await send_to_user_private(bot_client, user_private_id, "ℹ️ 当前群组没有已完成转发的频道", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 删除当前群组中这些频道的进度
    deleted_count = 0
    deleted_channels_info = []
    
    for channel_info in completed_channels:
        channel_link = channel_info["link"]
        
        if channel_link in channel_indices:
            # 记录被删除的频道信息
            deleted_channels_info.append(channel_info["name"])
            
            # 删除该频道在当前群组的进度
            del channel_indices[channel_link]
            deleted_count += 1
    
    # 保存更新后的进度
    saved_progress[str(target_chat_id)] = channel_indices
    save_progress(saved_progress)
    
    # 构建结果消息
    result_msg = [f"✅ **已删除 {deleted_count} 个频道的进度**"]
    result_msg.append("📝 **注意:**")
    result_msg.append("✅ 这些频道的进度已从当前群组删除")
    result_msg.append("✅ 频道仍在采集列表中，其他群组不受影响")
    result_msg.append("✅ 如需重新转发，请使用 /reset_progress 重置进度")
    
    for i, name in enumerate(deleted_channels_info[:5], 1):
        result_msg.append(f"{i}. {name}")
    
    if len(deleted_channels_info) > 5:
        result_msg.append(f"......等 {len(deleted_channels_info) - 5} 个频道")
    
    result_msg.append(f"\n📋 全局采集列表: {len(user_config['channels_to_collect'])} 个频道")
    result_msg.append("使用 /pdls 查看完整列表")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(result_msg), user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：设置实时转发目标频道
# ============================================================
async def set_realtime_target_for_channel(event, bot_client, user_client):
    """为采集频道设置实时转发目标频道"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    full_input = event.pattern_match.group(1).strip()
    parts = full_input.split()
    
    if len(parts) < 2:
        reply = await send_to_user_private(bot_client, user_private_id,
            "❌ 请提供参数。格式：/set_realtime_target <采集频道索引> <目标频道索引>\n"
            "使用 /pdls 查看采集频道索引\n"
            "使用 /list_targets 查看目标频道索引", user_client, 30)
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
    
    # 获取采集频道信息
    channel_link, channel_data = channels_list[collect_index]
    target_channel = targets[target_index]
    
    # 更新实时转发目标
    channel_data["realtime_target"] = {
        "link": target_channel,
        "index": target_index
    }
    
    # 更新配置
    updated_channels = dict(user_config["channels_to_collect"])
    updated_channels[channel_link] = channel_data
    update_user_config(user_config_id, channels_to_collect=updated_channels)
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id,
        f"✅ 已设置实时转发目标\n"
        f"📥 采集频道：{channel_data.get('display_name', channel_link)}\n"
        f"📤 实时转发到：{target_channel}\n"
        f"📡 该频道的新消息将自动转发到此目标", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply
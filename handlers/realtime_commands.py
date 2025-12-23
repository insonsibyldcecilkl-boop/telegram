from telethon import events
import asyncio
from shared import update_user_config
from config import save_config
from private_messaging import send_to_user_private, send_to_user_and_delete_command
from tasks import resend_message

# ============================================================
# 新增：/sscj 开始实时采集转发
# ============================================================
async def start_realtime_collect(event, bot_client, user_client):
    """开始实时采集转发指定频道的消息，反馈到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    channel_link = event.pattern_match.group(1).strip()
    
    # 验证频道链接格式
    if not (channel_link.startswith("https://t.me/") or channel_link.startswith("t.me/") or channel_link.startswith("@") or channel_link.isdigit() or channel_link.startswith("-100")):
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供有效的频道链接或用户名。格式可以是：\n"
            "- https://t.me/username\n"
            "- t.me/username\n"
            "- @username\n"
            "- 频道ID", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取用户配置
    user_config = get_user_config(user_config_id)
    
    # 检查是否已经在实时采集该频道
    if user_config_id in user_config["realtime_collecting_config"]:
        if channel_link in user_config["realtime_collecting_config"]:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"⚠️ 已经在实时采集该频道: {channel_link}", user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return
    
    # 添加到用户的实时采集配置
    updated_realtime_config = dict(user_config["realtime_collecting_config"])
    updated_realtime_config[channel_link] = True
    
    update_user_config(user_config_id, realtime_collecting_config=updated_realtime_config)
    
    # 保存配置
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        f"✅ 已开始实时采集转发频道: {channel_link}\n"
        f"📡 正在监听该频道的新消息...\n"
        f"📝 使用 /endsscj 停止实时采集", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：/endsscj 停止实时采集转发
# ============================================================
async def stop_realtime_collect(event, bot_client, user_client):
    """停止当前群组的所有实时采集转发，反馈到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    if not user_config["realtime_collecting_config"]:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "ℹ️ 当前群组没有正在进行实时采集转发", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取停止的频道数量
    stopped_channels = list(user_config["realtime_collecting_config"].keys())
    channel_count = len(stopped_channels)
    
    # 从用户配置中移除
    update_user_config(user_config_id, realtime_collecting_config={})
    
    # 保存配置
    save_config({})
    
    # 构建回复消息
    result_msg = f"✅ 已停止实时采集转发\n"
    result_msg += f"📋 停止的频道数量: {channel_count} 个\n"
    
    if channel_count > 0:
        result_msg += f"\n📡 已停止监听的频道:\n"
        for i, channel in enumerate(stopped_channels[:5], 1):
            result_msg += f"{i}. {channel}\n"
        
        if channel_count > 5:
            result_msg += f"...等 {channel_count - 5} 个频道\n"
    
    result_msg += f"\n💡 如需重新开始，请使用 /sscj <频道链接>"
    
    reply = await send_to_user_private(bot_client, user_private_id, result_msg, user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：查看实时采集状态
# ============================================================
async def show_realtime_status(event, bot_client, user_client):
    """显示实时采集转发的状态到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    status_msg = []
    
    if user_config["realtime_collecting_config"]:
        status_msg.append("📡 **实时采集转发状态:**")
        status_msg.append("✅ 正在实时采集以下频道:")
        
        for i, (channel_link, is_active) in enumerate(user_config["realtime_collecting_config"].items(), 1):
            if is_active:
                status_msg.append(f"{i}. {channel_link}")
        
        status_msg.append(f"\n📊 总计: {len(user_config['realtime_collecting_config'])} 个频道")
        status_msg.append(f"📝 使用 /endsscj 停止所有实时采集")
    else:
        status_msg.append("📡 **实时采集转发状态:**")
        status_msg.append("⏸️ 当前没有进行中的实时采集转发")
        status_msg.append(f"📝 使用 /sscj <频道链接> 开始实时采集")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(status_msg), user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：/delsscj 删除实时采集转发源频道
# ============================================================
async def delete_realtime_channel(event, bot_client, user_client):
    """删除当前群组的实时采集转发源频道，反馈到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    # 检查当前群组是否有实时采集频道
    if not user_config["realtime_collecting_config"]:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📡 当前群组没有进行中的实时采集转发\n使用 /sscj <频道链接> 开始实时采集", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取当前群组的实时采集频道
    channels = user_config["realtime_collecting_config"]
    channel_list = list(channels.keys())
    
    # 构建选择列表
    status_msg = ["📡 **当前群组的实时采集频道列表:**"]
    status_msg.append(f"共有 {len(channel_list)} 个频道正在实时采集:")
    
    for i, channel_link in enumerate(channel_list, 1):
        status_msg.append(f"{i}. {channel_link}")
    
    status_msg.append("\n📝 **删除方式:**")
    status_msg.append("1. 通过索引删除: `/delsscj <索引>`")
    status_msg.append("  例如: `/delsscj 1` 删除第一个频道")
    status_msg.append("2. 通过频道链接删除: `/delsscj <频道链接>`")
    status_msg.append("  例如: `/delsscj https://t.me/example`")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(status_msg), user_client, 30)
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：/delsscj <参数> 删除指定的实时采集频道
# ============================================================
async def delete_specific_realtime_channel(event, bot_client, user_client):
    """删除指定的实时采集转发源频道，反馈到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    input_param = event.pattern_match.group(1).strip()
    
    user_config = get_user_config(user_config_id)
    
    # 检查当前群组是否有实时采集频道
    if not user_config["realtime_collecting_config"]:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📡 当前群组没有进行中的实时采集转发", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    # 获取当前群组的实时采集频道
    channels = user_config["realtime_collecting_config"]
    channel_list = list(channels.keys())
    
    deleted_channel = None
    
    # 尝试通过索引删除
    if input_param.isdigit():
        index = int(input_param) - 1
        if 0 <= index < len(channel_list):
            deleted_channel = channel_list[index]
        else:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"❌ 索引 {input_param} 无效\n有效索引范围: 1-{len(channel_list)}", user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return
    
    # 如果索引删除失败，尝试通过链接匹配
    if not deleted_channel:
        matching_channels = []
        for channel_link in channel_list:
            if input_param.lower() in channel_link.lower():
                matching_channels.append(channel_link)
        
        if not matching_channels:
            reply = await send_to_user_private(bot_client, user_private_id, 
                f"❌ 未找到匹配的频道: {input_param}\n使用 /delsscj 查看频道列表", user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return
        
        if len(matching_channels) == 1:
            deleted_channel = matching_channels[0]
        else:
            # 多个匹配，显示列表让用户选择
            confirm_msg = [f"🔍 **找到多个匹配的频道:**"]
            confirm_msg.append(f"搜索: `{input_param}`")
            confirm_msg.append(f"匹配到 {len(matching_channels)} 个频道:")
            
            for i, channel in enumerate(matching_channels, 1):
                confirm_msg.append(f"{i}. {channel}")
            
            confirm_msg.append("\n📝 **请使用索引删除:**")
            confirm_msg.append("例如: `/delsscj 1`")
            
            reply = await send_to_user_private(bot_client, user_private_id, "\n".join(confirm_msg), user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return
    
    # 删除频道
    if deleted_channel in channels:
        updated_channels = dict(channels)
        del updated_channels[deleted_channel]
        
        update_user_config(user_config_id, realtime_collecting_config=updated_channels)
        save_config({})
        
        # 构建结果消息
        remaining_count = len(updated_channels)
        
        result_msg = [f"✅ **已删除实时采集频道**"]
        result_msg.append(f"**频道名称:** {deleted_channel}")
        result_msg.append(f"**剩余频道:** {remaining_count} 个")
        
        if remaining_count > 0:
            result_msg.append(f"\n📡 **当前实时采集频道:**")
            for i, channel in enumerate(list(updated_channels.keys())[:3], 1):
                result_msg.append(f"{i}. {channel}")
            
            if len(updated_channels) > 3:
                result_msg.append(f"...等 {len(updated_channels) - 3} 个频道")
        else:
            result_msg.append(f"\n📡 当前群组已无实时采集频道")
            result_msg.append(f"💡 使用 /sscj <频道链接> 重新添加")
        
        reply = await send_to_user_private(bot_client, user_private_id, "\n".join(result_msg), user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：实时采集转发的事件处理器
# ============================================================
async def handle_realtime_collect(event, user_client, realtime_collecting_config, filter_buttons, filter_links, global_additional_text, channels_to_collect):

    # 动态导入，避免循环导入
    """处理实时采集转发的消息，支持按频道设置目标"""
    # 检查消息是否有意义（避免处理系统消息等）
    if not event.message or not event.message.message and not event.message.media:
        return
    
    # 获取消息来源的频道信息
    try:
        chat = await event.get_chat()
        chat_id = chat.id
        chat_username = getattr(chat, 'username', None)
        chat_title = getattr(chat, 'title', None)
        
        # 构建可能的频道标识符
        possible_identifiers = []
        if chat_username:
            possible_identifiers.append(f"@{chat_username}")
            possible_identifiers.append(f"https://t.me/{chat_username}")
            possible_identifiers.append(f"t.me/{chat_username}")
        
        # 添加ID作为标识符
        possible_identifiers.append(str(chat_id))
        if chat_id < 0:  # 频道或群组ID
            possible_identifiers.append(f"-100{abs(chat_id)}")
        
    except Exception as e:
        print(f"[ERROR] 获取聊天信息失败: {e}")
        return
    
    # 检查所有用户的实时采集配置
    from shared import realtime_collecting_config as all_users_realtime_config
    
    for user_id, user_channels in all_users_realtime_config.items():
        for channel_link, is_active in user_channels.items():
            if not is_active:
                continue
            
            # 检查频道链接是否匹配
            if channel_link in possible_identifiers:
                try:
                    # 获取该用户的配置
                    user_config = get_user_config(user_id)
                    
                    # 检查是否开启了按钮过滤并且消息有按钮
                    if user_config["filter_buttons"] and hasattr(event.message, 'reply_markup') and event.message.reply_markup:
                        print(f"[实时采集] 用户 {user_id} 过滤按钮消息，跳过")
                        continue
                    
                    # 获取消息类型信息
                    msg_type = "文本"
                    if event.message.media:
                        if hasattr(event.message.media, 'photo'):
                            msg_type = "图片"
                        elif hasattr(event.message.media, 'document'):
                            doc = event.message.media.document
                            if doc and hasattr(doc, 'mime_type'):
                                if 'video' in doc.mime_type:
                                    msg_type = "视频"
                                elif 'audio' in doc.mime_type:
                                    msg_type = "音频"
                                else:
                                    msg_type = "文件"
                    
                    if getattr(event.message, 'grouped_id', None):
                        msg_type = "相册"
                    
                    # 获取频道显示名称
                    channel_display = channel_link
                    if chat_title:
                        channel_display = chat_title
                    elif chat_username:
                        channel_display = f"@{chat_username}"
                    
                    # 获取该源频道的配置
                    source_channel_config = user_config["channels_to_collect"].get(channel_link, {})
                    
                    # 获取实时转发目标
                    realtime_target = source_channel_config.get("realtime_target")
                    
                    # 如果没有设置实时转发目标，使用目标频道列表的第一个
                    if not realtime_target:
                        target_channels = source_channel_config.get("target_channels", [])
                        if target_channels:
                            realtime_target = target_channels[0]
                        else:
                            # 如果没有目标频道，转发到当前群组
                            realtime_target = {"link": user_id}
                    
                    print(f"[实时采集] 用户 {user_id} 开始转发 {channel_display} 的 {msg_type} 消息到 {realtime_target['link']}")
                    
                    # 使用用户的配置转发消息到指定目标
                    success = await resend_message(
                        realtime_target["link"], 
                        event.message, 
                        user_client, 
                        user_config["filter_buttons"], 
                        user_config["filter_links"], 
                        user_config["global_additional_text"]
                    )
                    
                    if success:
                        print(f"[实时采集] 用户 {user_id} 成功转发 {channel_display} 的消息到 {realtime_target['link']}")
                    else:
                        print(f"[实时采集] 用户 {user_id} 转发 {channel_display} 的消息到 {realtime_target['link']} 失败")
                    
                except Exception as e:
                    print(f"[ERROR] 用户 {user_id} 实时采集转发失败: {e}")
                    import traceback
                    traceback.print_exc()
from telethon import events
import asyncio
from shared import get_user_config, update_user_config
from config import load_progress, save_progress, save_config
from utils import delete_messages_after_delay
from private_messaging import send_to_user_private, send_to_user_and_delete_command

# ============================================================
# /stop 停止转发
# ============================================================
async def stop_forward(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    if user_config["active_target_channels"]:
        update_user_config(user_config_id, active_target_channels=False)
        
        # 保存所有用户的配置
        save_config({})
        
        reply = await send_to_user_private(bot_client, user_private_id, 
            "⏹️ 已停止转发，进度已保存\n下次使用 /cjls 将继续从上次位置开始转发", 
            user_client, 30)
    else:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "ℹ️ 当前没有活跃的转发任务", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /status 查看状态
# ============================================================
async def show_status(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    status_msg = []
    
    if user_config["channels_to_collect"]:
        status_msg.append("**📋 您的采集频道列表:**")
        for channel_link, data in user_config["channels_to_collect"].items():
            display_name = data.get("display_name", channel_link)
            msg_count = len(data["messages"])
            limit = data["limit"]
            limit_text = "无限制" if limit is None else f"{limit} 条"
            
            # 添加消息采集状态
            if msg_count > 0:
                status_msg.append(f"- {display_name} ✅")
                status_msg.append(f"  已采集: {msg_count} 条 | 限制: {limit_text}")
            else:
                status_msg.append(f"- {display_name} ⏳")
                status_msg.append(f"  未采集消息 | 限制: {limit_text}")
    else:
        status_msg.append("**📋 采集频道列表:** 暂无采集频道")
    
    if user_config["active_target_channels"]:
        status_msg.append("\n**🔄 状态:** 正在转发中...")
    else:
        status_msg.append("\n**⏸️ 状态:** 未启动转发")
    
    # 添加实时采集状态
    if user_config["realtime_collecting_config"]:
        realtime_count = len(user_config["realtime_collecting_config"])
        status_msg.append(f"\n**📡 实时采集状态:** 正在监听 {realtime_count} 个频道")
    else:
        status_msg.append("\n**📡 实时采集状态:** 未启用")
    
    if user_config["global_additional_text"]:
        preview = user_config["global_additional_text"][:50] + "..." if len(user_config["global_additional_text"]) > 50 else user_config["global_additional_text"]
        status_msg.append(f"\n**📝 全局附加文案:** {preview}")
    else:
        status_msg.append("\n**📝 全局附加文案:** 未设置")
    
    # 添加过滤状态
    status_msg.append(f"\n**🔘 按钮过滤:** {'✅ 开启' if user_config['filter_buttons'] else '❌ 关闭'}")
    status_msg.append(f"**🔗 链接过滤:** {'✅ 开启' if user_config['filter_links'] else '❌ 关闭'}")
    
    # 显示恢复进度
    saved_progress = load_progress()
    if user_config_id in saved_progress:
        user_progress = saved_progress[user_config_id]
        forwarded_count = user_progress.get("forwarded_count", 0)
        status_msg.append(f"\n**📊 已保存进度:** 已转发 {forwarded_count} 条消息")
    
    reply = await send_to_user_private(bot_client, user_private_id, "\n".join(status_msg), user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /progress 查看进度
# ============================================================
async def show_progress(event, bot_client, user_client):
    """显示当前转发进度到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    saved_progress = load_progress()
    
    if user_config_id in saved_progress:
        user_progress = saved_progress[user_config_id]
        channel_indices = user_progress.get("channel_indices", {})
        
        # 检查是否有进度，但对应的频道已不存在
        valid_channels = []
        invalid_channels = []
        
        for channel_link, current_idx in channel_indices.items():
            if channel_link in user_config["channels_to_collect"]:
                valid_channels.append((channel_link, current_idx))
            else:
                invalid_channels.append((channel_link, current_idx))
        
        # 如果有无效的频道进度，建议清理
        if invalid_channels:
            progress_msg = ["⚠️ **发现无效的频道进度**"]
            progress_msg.append("以下频道的进度存在，但频道已不存在:")
            
            for i, (channel_link, current_idx) in enumerate(invalid_channels[:3], 1):
                progress_msg.append(f"{i}. {channel_link} (进度: {current_idx})")
            
            if len(invalid_channels) > 3:
                progress_msg.append(f"...等 {len(invalid_channels) - 3} 个频道")
            
            progress_msg.append("\n💡 **建议操作:**")
            progress_msg.append("使用 /reset_progress 重置当前群组进度")
            
            reply = await send_to_user_private(bot_client, user_private_id, "\n".join(progress_msg), user_client, 30)
            await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
            return
        
        # 显示有效的进度
        progress_msg = ["📊 **您的转发进度**"]
        forwarded_count = user_progress.get("forwarded_count", 0)
        
        for channel_link, current_idx in channel_indices.items():
            if channel_link in user_config["channels_to_collect"]:
                channel_data = user_config["channels_to_collect"][channel_link]
                total_msgs = len(channel_data["messages"])
                display_name = channel_data.get("display_name", channel_link)
                
                if total_msgs > 0:
                    percentage = (current_idx / total_msgs * 100) if total_msgs > 0 else 0
                    progress_msg.append(
                        f"• {display_name}\n"
                        f"  进度: {current_idx}/{total_msgs} ({percentage:.1f}%)"
                    )
                else:
                    progress_msg.append(
                        f"• {display_name}\n"
                        f"  进度: {current_idx}/? (消息未采集)"
                    )
        
        progress_msg.append(f"\n✅ 总计已转发: {forwarded_count} 条消息")
        
        reply = await send_to_user_private(bot_client, user_private_id, "\n".join(progress_msg), user_client, 30)
    else:
        reply = await send_to_user_private(bot_client, user_private_id, "📊 当前没有进行中的转发任务", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /reset_progress 重置进度
# ============================================================
async def reset_progress(event, bot_client, user_client):
    """重置当前群组的转发进度，反馈到用户私聊"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    
    saved_progress = load_progress()
    if user_config_id in saved_progress:
        # 只删除该用户的进度
        saved_progress.pop(user_config_id, None)
        save_progress(saved_progress)
        reply = await send_to_user_private(bot_client, user_private_id, "🔄 已重置您的转发进度", user_client, 30)
    else:
        reply = await send_to_user_private(bot_client, user_private_id, "ℹ️ 当前没有保存的转发进度", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply
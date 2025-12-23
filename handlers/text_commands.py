from telethon import events
import asyncio
from shared import get_user_config, update_user_config
from config import save_config
from private_messaging import send_to_user_private, send_to_user_and_delete_command

# ============================================================
# 新增：/set_interval 设置转发间隔
# ============================================================
async def set_forward_interval(event, bot_client, user_client):
    """设置转发间隔时间"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    
    interval_input = event.pattern_match.group(1).strip()
    
    if not interval_input or not interval_input.isdigit():
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 请提供有效的间隔时间（秒）。格式：/set_interval <秒数>\n"
            "例如：/set_interval 60  （设置每个频道60秒转发一条）\n"
            "例如：/set_interval 30  （设置每个频道30秒转发一条）", 
            user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    interval = int(interval_input)
    
    if interval < 5:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 间隔时间太短，容易触发限制，建议至少5秒", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    if interval > 300:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "⚠️ 间隔时间超过5分钟，确定要设置这么长的间隔吗？\n"
            "使用 /set_interval_confirm 确认设置", user_client, 30)
        await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
        return reply
    
    update_user_config(user_config_id, forward_interval=interval)
    
    # 保存配置
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        f"✅ 已设置转发间隔为 {interval} 秒\n"
        f"📊 每个频道将每隔 {interval} 秒转发一条消息\n\n"
        f"💡 **注意事项:**\n"
        f"• 这个间隔是同一个频道连续两条消息之间的间隔\n"
        f"• 不同频道之间可以同时转发\n"
        f"• 避免设置太短间隔以防被限制", 
        user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# 新增：/interval_info 查看当前间隔设置
# ============================================================
async def show_forward_interval(event, bot_client, user_client):
    """查看当前转发间隔设置"""
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    interval = user_config.get("forward_interval", 60)
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        f"📊 **当前转发间隔设置**\n\n"
        f"⏰ **间隔时间**: {interval} 秒\n"
        f"📝 **说明**: 每个频道连续两条消息之间的转发间隔为 {interval} 秒\n\n"
        f"📋 **计算示例**:\n"
        f"• 1个频道，10条消息 → 大约需要 {interval * 10} 秒\n"
        f"• 3个频道，各10条消息 → 大约需要 {interval * 10} 秒（并行转发）\n\n"
        f"💡 **调整间隔**:\n"
        f"使用 /set_interval <秒数> 修改间隔时间\n"
        f"建议值: 10-120秒（避免被限制）", 
        user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /glan 过滤按钮内容
# ============================================================
async def toggle_filter_buttons(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    # 切换按钮过滤状态
    new_filter_buttons = not user_config["filter_buttons"]
    update_user_config(user_config_id, filter_buttons=new_filter_buttons)
    
    # 保存配置
    save_config({})
    
    if new_filter_buttons:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "✅ 已开启按钮过滤功能\n所有带按钮的消息将被跳过不转发", user_client, 30)
    else:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 已关闭按钮过滤功能\n所有消息将正常转发", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /gllj 过滤链接和@用户名
# ============================================================
async def toggle_filter_links(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    # 切换链接过滤状态
    new_filter_links = not user_config["filter_links"]
    update_user_config(user_config_id, filter_links=new_filter_links)
    
    # 保存配置
    save_config({})
    
    if new_filter_links:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "✅ 已开启链接过滤功能\n所有消息中的链接、超链接和@用户名将被自动删除", user_client, 30)
    else:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "❌ 已关闭链接过滤功能\n所有消息将保持原样转发", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /tjwa 添加全局文案
# ============================================================
async def set_additional_text(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    text_content = event.pattern_match.group(1).strip()
    
    update_user_config(user_config_id, global_additional_text=text_content)
    
    # 保存配置到文件
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        f"✅ 已设置您的全局附加文案：\n{text_content}\n\n所有转发的消息都会添加此文案到文本末尾。", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /tjwa_clear 清除全局文案
# ============================================================
async def clear_additional_text(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    
    update_user_config(user_config_id, global_additional_text="")
    
    # 保存配置
    save_config({})
    
    reply = await send_to_user_private(bot_client, user_private_id, 
        "✅ 已清除您的全局附加文案。", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply

# ============================================================
# /tjwa_show 查看当前文案
# ============================================================
async def show_additional_text(event, bot_client, user_client):
    user_private_id = event.sender_id  # 用户私聊ID
    user_config_id = str(event.chat_id)  # 用于配置的用户/群组ID
    user_config = get_user_config(user_config_id)
    
    if user_config["global_additional_text"]:
        reply = await send_to_user_private(bot_client, user_private_id, 
            f"📝 您的当前全局附加文案：\n{user_config['global_additional_text']}", user_client, 30)
    else:
        reply = await send_to_user_private(bot_client, user_private_id, 
            "📝 您当前没有设置全局附加文案。", user_client, 30)
    
    await send_to_user_and_delete_command(bot_client, user_client, event, "", 0)
    return reply
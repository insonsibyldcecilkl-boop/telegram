# keyword_handlers.py
import asyncio
from telethon import events
from shared import get_user_config, update_user_config
from config import save_config
from keyboards import Keyboards

# 用户状态，用于处理关键词输入
keyword_states = {}

async def manage_delete_keywords(event, bot_client, user_client):
    """管理删除关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 显示关键词管理菜单
    await event.edit(
        "🗑️ **关键词删除管理**\n\n"
        "选择操作：",
        buttons=Keyboards.get_keyword_menu("delete")
    )

async def manage_filter_keywords(event, bot_client, user_client):
    """管理过滤关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 显示关键词管理菜单
    await event.edit(
        "🚫 **关键词过滤管理**\n\n"
        "选择操作：",
        buttons=Keyboards.get_keyword_menu("filter")
    )

async def add_keyword(event, bot_client, user_client):
    """添加关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 获取关键词类型（delete或filter）
    callback_data = event.data.decode()
    keyword_type = callback_data.split("_")[2]  # "add_keyword_delete" 或 "add_keyword_filter"
    
    # 设置用户状态，等待输入关键词
    keyword_states[user_id] = {
        "state": f"waiting_for_{keyword_type}_keyword",
        "keyword_type": keyword_type,
        "timestamp": asyncio.get_event_loop().time()
    }
    
    await event.edit(
        f"✏️ 请发送要添加的{keyword_type}关键词：\n"
        f"（发送文本，支持多个关键词用逗号分隔）",
        buttons=Keyboards.get_back_button(f"manage_{keyword_type}_keywords")
    )

async def view_keywords(event, bot_client, user_client):
    """查看关键词列表"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 获取关键词类型
    callback_data = event.data.decode()
    keyword_type = callback_data.split("_")[2]
    
    # 获取用户配置
    user_config = get_user_config(user_id_str)
    keywords = user_config.get(f"{keyword_type}_keywords", [])
    
    if not keywords:
        message = f"📋 当前没有设置{keyword_type}关键词"
    else:
        message = f"📋 当前{keyword_type}关键词列表：\n\n"
        for i, keyword in enumerate(keywords, 1):
            message += f"{i}. {keyword}\n"
    
    message += f"\n关键词数量: {len(keywords)}"
    
    await event.edit(
        message,
        buttons=Keyboards.get_keyword_menu(keyword_type)
    )

async def remove_keyword(event, bot_client, user_client):
    """删除关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 获取关键词类型
    callback_data = event.data.decode()
    keyword_type = callback_data.split("_")[2]
    
    # 获取用户配置
    user_config = get_user_config(user_id_str)
    keywords = user_config.get(f"{keyword_type}_keywords", [])
    
    if not keywords:
        await event.edit(
            f"ℹ️ 当前没有设置{keyword_type}关键词",
            buttons=Keyboards.get_keyword_menu(keyword_type)
        )
        return
    
    # 设置用户状态，等待输入关键词索引
    keyword_states[user_id] = {
        "state": f"waiting_for_{keyword_type}_keyword_index",
        "keyword_type": keyword_type,
        "timestamp": asyncio.get_event_loop().time()
    }
    
    message = f"🗑️ 请输入要删除的{keyword_type}关键词编号：\n\n"
    for i, keyword in enumerate(keywords, 1):
        message += f"{i}. {keyword}\n"
    
    message += f"\n输入编号 (1-{len(keywords)}) 或输入 'all' 删除所有"
    
    await event.edit(
        message,
        buttons=Keyboards.get_back_button(f"manage_{keyword_type}_keywords")
    )

async def clear_keywords(event, bot_client, user_client):
    """清空所有关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 获取关键词类型
    callback_data = event.data.decode()
    keyword_type = callback_data.split("_")[2]
    
    # 确认清空
    await event.edit(
        f"⚠️ 确认清空所有{keyword_type}关键词？\n"
        f"此操作不可恢复！",
        buttons=Keyboards.get_confirmation_buttons(
            f"confirm_clear_{keyword_type}_keywords",
            f"manage_{keyword_type}_keywords"
        )
    )

async def confirm_clear_keywords(event, bot_client, user_client):
    """确认清空关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    # 获取关键词类型
    callback_data = event.data.decode()
    keyword_type = callback_data.split("_")[2]
    
    # 清空关键词
    update_user_config(user_id_str, **{f"{keyword_type}_keywords": []})
    save_config({})
    
    await event.edit(
        f"✅ 已清空所有{keyword_type}关键词",
        buttons=Keyboards.get_keyword_menu(keyword_type)
    )

async def handle_keyword_input(event, bot_client, user_client):
    """处理用户输入的关键词"""
    user_id = event.sender_id
    user_id_str = str(user_id)
    
    if user_id not in keyword_states:
        return
    
    user_state = keyword_states[user_id]
    keyword_type = user_state["keyword_type"]
    
    # 检查状态是否过期
    if asyncio.get_event_loop().time() - user_state["timestamp"] > 300:
        del keyword_states[user_id]
        return
    
    message_text = event.message.text.strip()
    
    # 处理添加关键词
    if user_state["state"] == f"waiting_for_{keyword_type}_keyword":
        if not message_text:
            await bot_client.send_message(
                user_id,
                "❌ 关键词不能为空",
                buttons=Keyboards.get_keyword_menu(keyword_type)
            )
            return
        
        # 获取现有关键词
        user_config = get_user_config(user_id_str)
        keywords = user_config.get(f"{keyword_type}_keywords", [])
        
        # 分割关键词（支持逗号分隔）
        new_keywords = [k.strip() for k in message_text.split(",") if k.strip()]
        
        # 添加新关键词（去重）
        added_count = 0
        for keyword in new_keywords:
            if keyword not in keywords:
                keywords.append(keyword)
                added_count += 1
        
        # 更新配置
        update_user_config(user_id_str, **{f"{keyword_type}_keywords": keywords})
        save_config({})
        
        del keyword_states[user_id]
        
        await bot_client.send_message(
            user_id,
            f"✅ 已添加 {added_count} 个{keyword_type}关键词\n"
            f"当前共有 {len(keywords)} 个{keyword_type}关键词",
            buttons=Keyboards.get_keyword_menu(keyword_type)
        )
    
    # 处理删除关键词
    elif user_state["state"] == f"waiting_for_{keyword_type}_keyword_index":
        user_config = get_user_config(user_id_str)
        keywords = user_config.get(f"{keyword_type}_keywords", [])
        
        if message_text.lower() == "all":
            # 删除所有关键词
            update_user_config(user_id_str, **{f"{keyword_type}_keywords": []})
            save_config({})
            message = f"✅ 已删除所有{keyword_type}关键词"
        elif message_text.isdigit():
            index = int(message_text) - 1
            if 0 <= index < len(keywords):
                removed_keyword = keywords.pop(index)
                update_user_config(user_id_str, **{f"{keyword_type}_keywords": keywords})
                save_config({})
                message = f"✅ 已删除{keyword_type}关键词: {removed_keyword}"
            else:
                message = f"❌ 编号无效，有效范围: 1-{len(keywords)}"
        else:
            message = "❌ 请输入有效的编号或 'all'"
        
        del keyword_states[user_id]
        
        await bot_client.send_message(
            user_id,
            message,
            buttons=Keyboards.get_keyword_menu(keyword_type)
        )
    
    # 删除用户消息
    try:
        await event.message.delete()
    except:
        pass
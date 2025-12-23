import asyncio
from utils import delete_messages_after_delay

async def send_to_user_private(bot_client, user_id, message, user_client=None, delete_after=30):
    """向用户私聊发送消息"""
    # 检查消息是否为空
    if not message or str(message).strip() == "":
        # 不再发送默认消息，直接返回None
        print(f"[INFO] 用户 {user_id}: 跳过发送空消息")
        return None
    
    try:
        # 发送消息到用户私聊
        reply = await bot_client.send_message(user_id, message)
        
        # 如果设置了延迟删除，安排删除
        if delete_after is not None and user_client and delete_after > 0:
            asyncio.create_task(delete_messages_after_delay(
                user_client, bot_client, None, reply, delete_after
            ))
        
        return reply
    except Exception as e:
        print(f"[ERROR] 无法向用户 {user_id} 发送私聊消息: {e}")
        return None

async def send_to_user_and_delete_command(bot_client, user_client, event, message, delete_after=30):
    """向用户私聊发送消息并删除原始命令"""
    user_private_id = event.sender_id
    
    # 检查消息是否为空
    if not message or str(message).strip() == "":
        # 如果是空消息，不发送任何反馈
        pass  # 不做任何操作
    else:
        # 只发送非空消息
        reply = await send_to_user_private(bot_client, user_private_id, message, user_client, delete_after)
    
    # 删除用户发送的命令（如果事件有message属性）
    try:
        if hasattr(event, 'message') and event.message:
            await event.message.delete()
    except Exception as e:
        print(f"[WARN] 无法删除用户命令消息: {e}")
    
    return reply if 'reply' in locals() else None
# simple_main.py
import asyncio
import os
import sys
from telethon import TelegramClient
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

API_ID = int(os.getenv("API_ID"))
API_HASH = os.getenv("API_HASH")
BOT_TOKEN = os.getenv("BOT_TOKEN")
PHONE_NUMBER = os.getenv("PHONE_NUMBER")

async def main():
    # 启动客户端
    bot_client = TelegramClient("bot_session", API_ID, API_HASH)
    user_client = TelegramClient("user_session", API_ID, API_HASH)
    
    try:
        # 先启动用户客户端获取用户ID
        await user_client.start(phone=PHONE_NUMBER)
        print("✅ 用户客户端已启动")
        
        # 获取用户信息
        user_me = await user_client.get_me()
        user_id = user_me.id
        print(f"👤 用户ID: {user_id}")
        
        # 再启动Bot客户端
        await bot_client.start(bot_token=BOT_TOKEN)
        print("✅ Bot客户端已启动")
        
        # 获取Bot信息
        bot_me = await bot_client.get_me()
        print(f"🤖 Bot用户名: @{bot_me.username}")
        
        # 测试按钮
        from keyboards import Keyboards
        
        async with bot_client:
            # 向用户发送测试菜单（不是向Bot自己）
            await bot_client.send_message(
                user_id,  # 使用用户ID，而不是"me"
                "📱 **测试菜单**\n\n点击下方按钮测试功能：",
                buttons=Keyboards.get_main_menu()
            )
            
            print(f"✅ 测试菜单已发送到用户 {user_id}")
            
            # 等待一段时间查看效果
            print("⏳ 等待30秒查看按钮是否正常工作...")
            await asyncio.sleep(30)
            
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # 确保客户端断开连接
        await bot_client.disconnect()
        await user_client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
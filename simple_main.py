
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
        await user_client.start(phone=PHONE_NUMBER)
        print("✅ 用户客户端已启动")
        
        await bot_client.start(bot_token=BOT_TOKEN)
        print("✅ Bot客户端已启动")
        
        # 测试按钮
        from keyboards import Keyboards
        
        async with bot_client:
            me = await bot_client.get_me()
            print(f"🤖 Bot用户名: @{me.username}")
            
            # 发送测试菜单
            await bot_client.send_message(
                "me",  # 发送给自己
                "📱 **测试菜单**",
                buttons=Keyboards.get_main_menu()
            )
            
            print("✅ 测试菜单已发送，请检查私聊")
            await asyncio.sleep(10)
            
    except Exception as e:
        print(f"❌ 错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
    
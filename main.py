# main.py
import asyncio
from shared import init_user_config

if __name__ == "__main__":
    try:
        from clients import start_clients
        asyncio.run(start_clients())
    except KeyboardInterrupt:
        print("\n程序被用户中断，正在退出...")
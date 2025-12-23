# config.py
import os
import json

PROGRESS_FILE = "progress.json"
CONFIG_FILE = "config.json"

# 加载保存的进度（按用户分开）
def load_progress():
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] 加载进度文件失败: {e}")
    return {}

# 加载保存的配置（按用户分开）
def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] 加载配置文件失败: {e}")
    return {
        "channels": {},
        "active_target_channels": {},
        "global_additional_text": {},
        "realtime_collecting_config": {},
        "filter_buttons": {},
        "filter_links": {},
        "target_channels": {},  # 新增：目标频道配置
        "delete_keywords": {},  # 新增：删除关键词配置
        "filter_keywords": {},  # 新增：过滤关键词配置
        "forward_interval": {}  # 新增：转发间隔配置
    }

# ==================== 新增：保存进度到文件 ====================
def save_progress(data):
    """保存进度到文件"""
    try:
        with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[ERROR] 保存进度失败: {e}")

# 保存配置到文件（按用户分开）
def save_config(data):
    """保存所有用户的配置到文件"""
    try:
        # 从 shared 模块导入最新的用户配置
        from shared import (
            channels_to_collect, active_target_channels, global_additional_text, 
            realtime_collecting_config, filter_buttons, filter_links, 
            target_channels, delete_keywords, filter_keywords, forward_interval  # 新增导入
        )
        
        # 构建配置字典
        user_config = {
            "channels": {},
            "active_target_channels": {},
            "global_additional_text": {},
            "realtime_collecting_config": {},
            "filter_buttons": {},
            "filter_links": {},
            "target_channels": {},  # 新增：目标频道
            "delete_keywords": {},  # 新增：删除关键词
            "filter_keywords": {},  # 新增：过滤关键词
            "forward_interval": {}  # 新增：转发间隔
        }
        
        # 遍历所有用户
        for user_id in channels_to_collect:
            # 保存频道配置
            user_config["channels"][user_id] = {}
            for channel_link, channel_data in channels_to_collect[user_id].items():
                user_config["channels"][user_id][channel_link] = {
                    "limit": channel_data.get("limit"),
                    "display_name": channel_data.get("display_name", channel_link)
                }
            
            # 保存其他配置
            user_config["active_target_channels"][user_id] = active_target_channels.get(user_id, False)
            user_config["global_additional_text"][user_id] = global_additional_text.get(user_id, "")
            user_config["realtime_collecting_config"][user_id] = realtime_collecting_config.get(user_id, {})
            user_config["filter_buttons"][user_id] = filter_buttons.get(user_id, False)
            user_config["filter_links"][user_id] = filter_links.get(user_id, False)
            user_config["target_channels"][user_id] = target_channels.get(user_id, [])
            
            # 新增：保存关键词配置
            user_config["delete_keywords"][user_id] = delete_keywords.get(user_id, [])
            user_config["filter_keywords"][user_id] = filter_keywords.get(user_id, [])
            
            # 新增：保存转发间隔配置
            user_config["forward_interval"][user_id] = forward_interval.get(user_id, 60)
        
        # 保存到文件
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(user_config, f, ensure_ascii=False, indent=2)
            
        print(f"[INFO] 配置已保存，共 {len(channels_to_collect)} 个用户")
        
    except Exception as e:
        print(f"[ERROR] 保存配置失败: {e}")
        import traceback
        traceback.print_exc()
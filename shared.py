# shared.py
# -------------------- 运行时数据 --------------------
# 从文件加载配置
from config import load_config

saved_config = load_config()

# 使用字典存储各用户的配置
channels_to_collect = {}  # {用户ID: {频道链接: {messages: [], limit: None}}}
active_target_channels = {}  # {用户ID: True}
global_additional_text = {}  # {用户ID: "文案内容"}
realtime_collecting_config = {}  # {用户ID: {频道链接: True}}
filter_buttons = {}  # {用户ID: True/False}
filter_links = {}  # {用户ID: True/False}
target_channels = {}  # 新增：目标频道 {用户ID: [频道链接1, 频道链接2, ...]}
forward_interval = {}  # 新增：转发间隔 {用户ID: 60} 单位：秒
delete_keywords = {}  # {用户ID: ["关键词1", "关键词2"]} - 删除关键词
filter_keywords = {}  # {用户ID: ["关键词1", "关键词2"]} - 过滤不转发

def init_user_config(user_id):
    """初始化用户的配置"""
    user_id_str = str(user_id)
    
    # 初始化字典（如果不存在）
    if user_id_str not in channels_to_collect:
        channels_to_collect[user_id_str] = {}
    
    if user_id_str not in active_target_channels:
        active_target_channels[user_id_str] = False
    
    if user_id_str not in global_additional_text:
        global_additional_text[user_id_str] = ""
    
    if user_id_str not in realtime_collecting_config:
        realtime_collecting_config[user_id_str] = {}
    
    if user_id_str not in filter_buttons:
        filter_buttons[user_id_str] = False
    
    if user_id_str not in filter_links:
        filter_links[user_id_str] = False
    
    if user_id_str not in target_channels:
        target_channels[user_id_str] = []  # 新增：初始化目标频道列表
    
    if user_id_str not in forward_interval:
        forward_interval[user_id_str] = 60  # 默认60秒
    
    if user_id_str not in target_channels:
        target_channels[user_id_str] = []  # 新增：初始化目标频道列表

    if user_id_str not in delete_keywords:
        delete_keywords[user_id_str] = []
    
    if user_id_str not in filter_keywords:
        filter_keywords[user_id_str] = []

def get_user_config(user_id):
    """获取用户的配置"""
    user_id_str = str(user_id)
    init_user_config(user_id)
    
    return {
        "channels_to_collect": channels_to_collect.get(user_id_str, {}),
        "active_target_channels": active_target_channels.get(user_id_str, False),
        "global_additional_text": global_additional_text.get(user_id_str, ""),
        "realtime_collecting_config": realtime_collecting_config.get(user_id_str, {}),
        "filter_buttons": filter_buttons.get(user_id_str, False),
        "filter_links": filter_links.get(user_id_str, False),
        "target_channels": target_channels.get(user_id_str, []),  # 新增：返回目标频道
        "forward_interval": forward_interval.get(user_id_str, 60),  # 新增：返回转发间隔
        "delete_keywords": delete_keywords.get(user_id_str, []),  # 新增
        "filter_keywords": filter_keywords.get(user_id_str, [])  # 新增
    }

def update_user_config(user_id, **kwargs):
    """更新用户的配置"""
    user_id_str = str(user_id)
    init_user_config(user_id)
    
    for key, value in kwargs.items():
        if key == "channels_to_collect":
            channels_to_collect[user_id_str] = value
        elif key == "active_target_channels":
            active_target_channels[user_id_str] = value
        elif key == "global_additional_text":
            global_additional_text[user_id_str] = value
        elif key == "realtime_collecting_config":
            realtime_collecting_config[user_id_str] = value
        elif key == "filter_buttons":
            filter_buttons[user_id_str] = value
        elif key == "filter_links":
            filter_links[user_id_str] = value
        elif key == "target_channels":  # 新增：处理目标频道
            target_channels[user_id_str] = value
        elif key == "target_channels":  # 新增：处理目标频道
            target_channels[user_id_str] = value
        elif key == "forward_interval":  # 新增：处理转发间隔
            forward_interval[user_id_str] = value
        elif key == "delete_keywords":  # 新增
            delete_keywords[user_id_str] = value
        elif key == "filter_keywords":  # 新增
            filter_keywords[user_id_str] = value

# 初始化所有现有用户的配置（从保存的配置中加载）
def init_all_users():
    """从保存的配置中初始化所有用户"""
    for user_id in saved_config.get("channels", {}).keys():
        init_user_config(user_id)
        
        # 加载用户频道列表
        user_channels = saved_config.get("channels", {}).get(user_id, {})
        for channel_link, channel_data in user_channels.items():
            channels_to_collect[user_id][channel_link] = {
                "messages": [],
                "limit": channel_data.get("limit"),
                "display_name": channel_data.get("display_name", channel_link)
                
            }
        
        # 加载其他配置
        active_target_channels[user_id] = saved_config.get("active_target_channels", {}).get(user_id, False)
        global_additional_text[user_id] = saved_config.get("global_additional_text", {}).get(user_id, "")
        realtime_collecting_config[user_id] = saved_config.get("realtime_collecting_config", {}).get(user_id, {})
        filter_buttons[user_id] = saved_config.get("filter_buttons", {}).get(user_id, False)
        filter_links[user_id] = saved_config.get("filter_links", {}).get(user_id, False)
        target_channels[user_id] = saved_config.get("target_channels", {}).get(user_id, [])  # 新增：加载目标频道
        # 新增：加载关键词配置
        delete_keywords[user_id] = saved_config.get("delete_keywords", {}).get(user_id, [])
        filter_keywords[user_id] = saved_config.get("filter_keywords", {}).get(user_id, [])
        
        # 新增：加载转发间隔配置
        forward_interval[user_id] = saved_config.get("forward_interval", {}).get(user_id, 60)

# 在模块加载时初始化所有用户
init_all_users()
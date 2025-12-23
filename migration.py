# migration.py
import json

def migrate_old_config():
    """将旧版本的全局配置迁移为按群组配置"""
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            config = json.load(f)
        
        # 检查是否有旧格式的数据
        if "channels" in config and isinstance(config["channels"], dict):
            # 已经是新格式，无需迁移
            return
        
        # 保存全局频道配置
        old_channels = config.get("channels", {})
        
        # 为每个活跃的群组创建独立的频道配置
        active_groups = config.get("active_target_channels", {})
        migrated_channels = {}
        
        for group_id in active_groups.keys():
            migrated_channels[group_id] = old_channels
        
        # 更新配置
        config["channels"] = migrated_channels
        
        # 保存旧配置备份
        with open("config_backup.json", "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # 保存新配置
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        print("✅ 配置迁移完成")
        
    except Exception as e:
        print(f"❌ 配置迁移失败: {e}")

if __name__ == "__main__":
    migrate_old_config()
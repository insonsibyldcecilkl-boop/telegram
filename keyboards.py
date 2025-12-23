# keyboards.py
from telethon import Button

class Keyboards:
    """按钮键盘生成器"""
    
    @staticmethod
    def get_main_menu():
        """主菜单键盘"""
        return [
            [
                Button.inline("📥 添加采集频道", b"add_channel"),
                Button.inline("📋 频道列表", b"channel_list")
            ],
            [
                Button.inline("🎯 目标频道管理", b"target_menu"),
                Button.inline("🔄 开始采集转发", b"start_collect")
            ],
            [
                Button.inline("⏹️ 停止转发", b"stop_forward"),
                Button.inline("📊 查看状态", b"check_status")
            ],
            [
                Button.inline("📈 查看进度", b"check_progress"),
                Button.inline("⚙️ 设置选项", b"settings_menu")
            ],
            [
                Button.inline("📡 实时采集", b"realtime_menu"),
                Button.inline("🔄 重置进度", b"reset_progress")
            ],
            [
                Button.inline("🗑️ 清理操作", b"cleanup_menu"),
                Button.inline("ℹ️ 帮助信息", b"show_help")
            ]
        ]
    
    @staticmethod
    def get_target_menu():
        """目标频道管理菜单"""
        return [
            [
                Button.inline("➕ 添加目标频道", b"add_target"),
                Button.inline("📋 查看目标列表", b"list_targets")
            ],
            [
                Button.inline("🗑️ 移除目标频道", b"remove_target"),
                Button.inline("🔄 设置主要目标", b"set_main_target")
            ],
            [
                Button.inline("🧹 清空所有目标", b"clear_targets"),
                Button.inline("🔙 返回主菜单", b"main_menu")
            ]
        ]
    
    @staticmethod
    def get_channel_management_menu():
        """频道管理菜单"""
        return [
            [
                Button.inline("📋 频道列表", b"channel_list"),
                Button.inline("🎯 目标管理", b"target_menu")
            ],
            [
                Button.inline("🔗 频道详情", b"show_channel_detail"),
                Button.inline("➕ 添加目标", b"add_target_to_channel")
            ],
            [
                Button.inline("📡 设置实时目标", b"set_realtime_target"),
                Button.inline("🗑️ 移除目标", b"remove_target_from")
            ],
            [
                Button.inline("🔄 批量设置", b"batch_set_targets"),
                Button.inline("🎛️ 管理菜单", b"manage_channels")
            ],
            [
                Button.inline("🔙 返回主菜单", b"main_menu")
            ]
        ]
    
    @staticmethod
    def get_settings_menu():
        """设置菜单键盘"""
        return [
            [
                Button.inline("📝 文案设置", b"text_settings"),
                Button.inline("🔘 按钮过滤", b"filter_buttons")
            ],
            [
                Button.inline("🔗 链接过滤", b"filter_links"),
                Button.inline("⚡ 实时采集设置", b"realtime_settings")
            ],
            [
                Button.inline("🔙 返回主菜单", b"main_menu")
            ]
        ]
    
    @staticmethod
    def get_text_settings_menu():
        """文案设置菜单"""
        return [
            [
                Button.inline("📝 添加全局文案", b"add_global_text"),
                Button.inline("🗑️ 清除文案", b"clear_global_text")
            ],
            [
                Button.inline("👁️ 查看当前文案", b"view_global_text"),
                Button.inline("🔙 返回设置", b"settings_menu")
            ],
            [  # 新增行
                Button.inline("🗑️ 关键词删除", b"manage_delete_keywords"),
                Button.inline("🚫 关键词过滤", b"manage_filter_keywords")
            ]
        ]
    
    @staticmethod
    def get_keyword_menu(keyword_type="delete"):
        """关键词管理菜单"""
        return [
            [
                Button.inline("➕ 添加关键词", f"add_keyword_{keyword_type}".encode()),
                Button.inline("📋 查看关键词", f"view_keywords_{keyword_type}".encode())
            ],
            [
                Button.inline("🗑️ 删除关键词", f"remove_keyword_{keyword_type}".encode()),
                Button.inline("🧹 清空关键词", f"clear_keywords_{keyword_type}".encode())
            ],
            [
                Button.inline("🔙 返回设置", b"text_settings")
            ]
        ]

    @staticmethod
    def get_realtime_menu():
        """实时采集菜单"""
        return [
            [
                Button.inline("▶️ 开始实时采集", b"start_realtime"),
                Button.inline("⏹️ 停止实时采集", b"stop_realtime")
            ],
            [
                Button.inline("📊 实时采集状态", b"realtime_status"),
                Button.inline("🗑️ 管理实时源", b"manage_realtime")
            ],
            [
                Button.inline("🔙 返回主菜单", b"main_menu")
            ]
        ]
    
    @staticmethod
    def get_cleanup_menu():
        """清理操作菜单"""
        return [
            [
                Button.inline("🗑️ 清空采集列表", b"clear_collection"),
                Button.inline("🗑️ 移除单个频道", b"remove_single_channel")
            ],
            [
                Button.inline("✅ 删除完成频道", b"delete_completed"),
                Button.inline("🔙 返回主菜单", b"main_menu")
            ]
        ]
        
    @staticmethod
    def get_no_action_button():
        """无操作按钮（用于占位）"""
        return [[Button.inline("   ", b"no_action")]]
    
    @staticmethod
    def get_confirmation_buttons(confirm_action, cancel_action="main_menu"):
        """确认对话框按钮"""
        return [
            [
                Button.inline("✅ 确认", confirm_action.encode() if isinstance(confirm_action, str) else confirm_action),
                Button.inline("❌ 取消", cancel_action.encode() if isinstance(cancel_action, str) else cancel_action)
            ]
        ]
    @staticmethod
    def get_speed_menu():
        """转发速度设置菜单"""
        return [
            [
                Button.inline("⚡ 快速 (10秒)", b"set_interval_10"),
                Button.inline("🚗 中速 (30秒)", b"set_interval_30")
            ],
            [
                Button.inline("🚶 慢速 (60秒)", b"set_interval_60"),
                Button.inline("🐢 极慢 (120秒)", b"set_interval_120")
            ],
            [
                Button.inline("📊 查看当前设置", b"show_interval"),
                Button.inline("🔙 返回主菜单", b"main_menu")
            ]
        ]
    
    @staticmethod
    def get_channel_list_buttons(channels, current_page=0, page_size=10):
        """频道列表分页按钮"""
        buttons = []
        
        # 计算分页
        page_size = 10
        total_pages = (len(channels) + page_size - 1) // page_size
        start_idx = current_page * page_size
        end_idx = min(start_idx + page_size, len(channels))
        
        # 转换为列表并排序以确保顺序稳定
        channel_list = list(channels.items())
        
        # 显示当前页的频道
        for i, (channel_link, channel_data) in enumerate(channel_list[start_idx:end_idx], start=1):
            global_index = start_idx + i - 1  # 计算全局索引
            display_name = channel_data.get("display_name", channel_link)
            if len(display_name) > 20:
                display_name = display_name[:17] + "..."
            
            # 显示消息数量
            msg_count = len(channel_data["messages"])
            status = "✅" if msg_count > 0 else "⏳"
            
            # 按钮文本
            button_text = f"{status} {display_name} ({msg_count})"
            
            
            # 每行两个按钮：查看详情 + 快速设置目标
            buttons.append([
                Button.inline(button_text, f"channel_detail_{channel_link}_{current_page}".encode()),
                Button.inline("🎯", f"set_target_quick_{channel_link}_{global_index}_{current_page}".encode())
            ])
        
        # 分页控制按钮
        nav_buttons = []
        if current_page > 0:
            nav_buttons.append(Button.inline("◀️ 上一页", f"channel_page_{current_page-1}".encode()))
    
        nav_buttons.append(Button.inline(f"第 {current_page+1}/{total_pages} 页", b"no_action"))
    
        if current_page < total_pages - 1:
            nav_buttons.append(Button.inline("下一页 ▶️", f"channel_page_{current_page+1}".encode()))
            
        if nav_buttons:
            buttons.append(nav_buttons)
        
        # 返回按钮
        buttons.append([Button.inline("🔙 返回主菜单", b"main_menu")])
        
        return buttons
    
    @staticmethod
    def get_channel_detail_buttons(channel_link, back_page=0):
        """频道详情操作按钮"""
        return [
            [
                Button.inline("🗑️ 移除频道", f"remove_channel_{channel_link}".encode()),
                Button.inline("📊 查看详情", f"show_channel_detail".encode())
            ],
            [
                Button.inline("◀️ 返回列表", f"channel_page_{back_page}".encode()),
                Button.inline("🔙 主菜单", b"main_menu")
            ]
        ]
    
    @staticmethod
    def get_back_button(back_to="main_menu"):
        """返回按钮"""
        return [[Button.inline("🔙 返回", back_to.encode() if isinstance(back_to, str) else back_to)]]
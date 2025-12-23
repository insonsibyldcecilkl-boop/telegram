# tasks.py
import asyncio
import time  # 新增：用于记录时间
from telethon.tl.functions.messages import GetHistoryRequest
from utils import get_media_info, add_global_text_to_message, delete_messages_after_delay
from config import load_progress, save_progress, save_config
from shared import get_user_config, update_user_config  # 添加这行导入

def retry_on_busy_error(max_retries=3, delay=5):
    """重试装饰器，专门处理WorkerBusyTooLongRetryError"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    error_str = str(e)
                    
                    # 检查是否是WorkerBusyTooLongRetryError
                    if "WorkerBusyTooLongRetryError" in error_str or "telegram workers are too busy" in error_str.lower():
                        print(f"[WARN] Telegram服务器繁忙 (尝试 {attempt+1}/{max_retries})，等待 {delay} 秒后重试")
                        await asyncio.sleep(delay)
                    else:
                        # 其他错误，直接抛出
                        raise e
            
            # 所有重试都失败
            print(f"[ERROR] 重试 {max_retries} 次后仍然失败: {last_exception}")
            raise last_exception
        return wrapper
    return decorator

# ============================================================
# 新增：加载用户进度（兼容旧格式）
# ============================================================
def load_user_progress(user_id):
    """加载指定用户的进度，兼容旧格式"""
    saved_progress = load_progress()
    user_progress = saved_progress.get(str(user_id), {})
    
    # 如果是旧格式（直接是channel_indices字典），则转换为新格式
    if user_progress and "channel_indices" not in user_progress:
        # 旧格式，整个字典就是channel_indices
        return {
            "channel_indices": user_progress,
            "forwarded_count": 0
        }
    else:
        # 新格式，直接返回
        return user_progress

# ============================================================
# 辅助函数
# ============================================================
async def fetch_channels_and_start(target_chat_id, channels_to_fetch, user_client, bot_client, channels_to_collect, active_target_channels, global_additional_text, filter_buttons, filter_links, realtime_collecting_config):
    """重新采集频道消息后启动转发任务"""
    try:
        user_id = str(target_chat_id)
        print(f"[INFO] 开始为用户 {user_id} 采集频道消息")
        
        # 发送采集开始通知
        try:
            start_msg = await bot_client.send_message(
                target_chat_id,
                f"🔄 开始采集 {len(channels_to_fetch)} 个频道的消息...\n"
                f"采集完成后将自动继续转发"
            )
            # 30秒后删除开始通知
            asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, start_msg, 30))
        except Exception as e:
            print(f"[WARN] 无法发送采集开始通知到群组 {target_chat_id}: {e}")
        
        # 重新采集消息
        success_count = 0
        fail_count = 0
        
        for channel_link in channels_to_fetch:
            try:
                # 使用用户的频道列表
                success = await fetch_channel_history(channel_link, user_client, channels_to_collect)
                if success:
                    success_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f"[ERROR] 采集频道 {channel_link} 失败: {e}")
                fail_count += 1
        
        # 发送采集完成通知
        try:
            if success_count > 0:
                result_msg = await bot_client.send_message(
                    target_chat_id,
                    f"✅ 消息采集完成\n"
                    f"✅ 成功: {success_count} 个频道\n"
                    f"❌ 失败: {fail_count} 个频道\n"
                    f"正在启动转发任务..."
                )
            else:
                result_msg = await bot_client.send_message(
                    target_chat_id,
                    f"❌ 消息采集失败\n"
                    f"❌ 所有 {fail_count} 个频道采集失败\n"
                    f"无法继续转发任务"
                )
            
            # 30秒后删除结果通知
            asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, result_msg, 30))
        except Exception as e:
            print(f"[WARN] 无法发送采集结果通知到群组 {target_chat_id}: {e}")
        
        if success_count > 0:
            print(f"[INFO] 频道消息采集完成，启动转发任务")
            
            # 启动转发任务
            asyncio.create_task(schedule_forward(
                target_chat_id, 
                user_client, 
                bot_client, 
                channels_to_collect, 
                active_target_channels,
                global_additional_text, 
                filter_buttons, 
                filter_links, 
                realtime_collecting_config
            ))
        else:
            print(f"[ERROR] 没有成功采集任何频道的消息，无法启动转发")
            
            # 标记为非活跃状态
            update_user_config(user_id, active_target_channels=False)
            
    except Exception as e:
        print(f"[ERROR] 采集并启动任务失败: {e}")

# ============================================================
# 拉取频道所有历史消息
# ============================================================
async def fetch_channel_history(channel_link, user_client, channels_to_collect):
    try:
        print(f"[开始采集] {channel_link}")
        
        # 清理频道链接，移除可能的空格和额外参数
        clean_link = channel_link.split()[0] if ' ' in channel_link else channel_link
        
        # 尝试解析实体
        try:
            entity = await user_client.get_entity(clean_link)
        except Exception as e:
            print(f"[ERROR] 无法解析实体 {clean_link}: {e}")
            # 尝试其他格式
            if clean_link.startswith("https://t.me/"):
                username = clean_link.replace("https://t.me/", "")
                try:
                    entity = await user_client.get_entity(username)
                except:
                    try:
                        entity = await user_client.get_entity("@" + username)
                    except:
                        raise ValueError(f"无法解析频道链接: {clean_link}")
            elif clean_link.startswith("t.me/"):
                username = clean_link.replace("t.me/", "")
                try:
                    entity = await user_client.get_entity(username)
                except:
                    try:
                        entity = await user_client.get_entity("@" + username)
                    except:
                        raise ValueError(f"无法解析频道链接: {clean_link}")
            else:
                raise
        
        # 获取频道信息用于显示
        channel_name = getattr(entity, 'title', getattr(entity, 'username', clean_link))
        channels_to_collect[channel_link]["display_name"] = channel_name
        
        collected = []
        offset_id = 0
        limit = channels_to_collect[channel_link]["limit"]
        
        if limit is None:
            print(f"[INFO] 开始采集频道: {channel_name}, 限制: 无限制（采集全部消息）")
        else:
            print(f"[INFO] 开始采集频道: {channel_name}, 限制: {limit} 条消息")

        while True:
            # 计算本次请求的数量
            batch_limit = 100  # 每次最多请求100条
            if limit is not None:
                remaining = limit - len(collected)
                if remaining <= 0:
                    break
                batch_limit = min(100, remaining)
        
            history = await user_client(GetHistoryRequest(
                peer=entity,
                limit=batch_limit,
                offset_id=offset_id,
                offset_date=None,
                max_id=0,
                min_id=0,
                add_offset=0,
                hash=0
            ))
    
            batch = history.messages
            if not batch:
                break
        
            for msg in batch:
                if msg.message or msg.media:
                    collected.append(msg)
    
            offset_id = batch[-1].id
    
            # 如果设置了限制，检查是否达到
            if limit is not None and len(collected) >= limit:
                collected = collected[:limit]
                break
    
            # 如果没有更多消息，退出循环
            if len(batch) < batch_limit:
                break
        
        # 反转消息顺序（从旧到新）
        channels_to_collect[channel_link]["messages"] = collected[::-1]
        print(f"[采集完成] {channel_name} 获取 {len(collected)} 条消息")
        return True
        
    except Exception as e:
        print(f"[ERROR] 获取 {channel_link} 历史消息失败: {e}")
        # 从采集列表中移除失败的频道
        if channel_link in channels_to_collect:
            del channels_to_collect[channel_link]
        return False

# ============================================================
# 获取相册中的所有消息
# ============================================================
async def get_album_messages(user_client, chat_id, grouped_id, original_msg_id=None):
    """获取相册中的所有消息（优化版）"""
    try:
        print(f"[INFO] 开始获取相册消息，grouped_id: {grouped_id}, 原始消息ID: {original_msg_id}, 聊天ID: {chat_id}")
        # 新增：获取用户配置
        from shared import get_user_config
        from utils import apply_keyword_filters
        
        # 获取用户ID
        user_id_str = str(target_chat_id)
        user_config = get_user_config(user_id_str)
        delete_keywords = user_config.get("delete_keywords", [])
        filter_keywords = user_config.get("filter_keywords", [])
        
        print(f"[DEBUG] 用户 {user_id_str} 关键词配置: 删除={delete_keywords}, 过滤={filter_keywords}")
        
        album_messages = []
        
        # 方法1：使用 get_messages 获取附近的消息
        try:
            print(f"[INFO] 方法1: 获取消息ID {original_msg_id} 附近的消息")
            # 获取原始消息前后10条消息
            messages = await user_client.get_messages(
                chat_id,
                min_id=original_msg_id - 10 if original_msg_id and original_msg_id > 10 else 0,
                max_id=original_msg_id + 10 if original_msg_id else original_msg_id + 10,
                limit=20
            )
            
            for msg in messages:
                if hasattr(msg, 'grouped_id') and msg.grouped_id == grouped_id:
                    if msg not in album_messages:  # 避免重复
                        album_messages.append(msg)
                        print(f"[INFO] 找到相册消息 ID: {msg.id}, 有文本: {bool(msg.message and msg.message.strip())}, 有媒体: {bool(msg.media)}")
            
            # 按消息ID排序（从旧到新）
            album_messages.sort(key=lambda x: x.id)
            
        except Exception as e:
            print(f"[WARN] 方法1获取相册消息失败: {e}")
        
        # 如果方法1没有找到足够多的消息，使用方法2
        if len(album_messages) <= 1:
            print(f"[INFO] 方法1只找到 {len(album_messages)} 条消息，尝试方法2...")
            
            try:
                # 方法2：使用 iter_messages 搜索更广泛的范围
                search_count = 0
                async for message in user_client.iter_messages(
                    chat_id, 
                    limit=50,  # 搜索50条消息
                    offset_id=original_msg_id if original_msg_id else 0,
                    reverse=True
                ):
                    if hasattr(message, 'grouped_id') and message.grouped_id == grouped_id:
                        if message not in album_messages:  # 避免重复
                            album_messages.append(message)
                            print(f"[INFO] 方法2找到相册消息 ID: {message.id}")
                    
                    search_count += 1
                    if search_count >= 50:
                        break
                
                # 再次排序
                album_messages.sort(key=lambda x: x.id)
                
            except Exception as e:
                print(f"[WARN] 方法2获取相册消息失败: {e}")
        
        # 方法3：直接获取原始消息
        if not album_messages and original_msg_id:
            print(f"[INFO] 尝试方法3: 直接获取原始消息 {original_msg_id}")
            try:
                msg = await user_client.get_messages(chat_id, ids=original_msg_id)
                if msg and hasattr(msg, 'grouped_id') and msg.grouped_id == grouped_id:
                    album_messages.append(msg)
                    print(f"[INFO] 获取到原始消息: {msg.id}")
            except Exception as e:
                print(f"[WARN] 获取原始消息失败: {e}")
        
        if album_messages:
            print(f"[INFO] 成功获取相册 {grouped_id}，包含 {len(album_messages)} 条消息")
            print(f"[INFO] 消息ID范围: {album_messages[0].id} - {album_messages[-1].id}")
            # 统计文本和媒体情况
            text_count = sum(1 for msg in album_messages if msg.message and msg.message.strip())
            media_count = sum(1 for msg in album_messages if msg.media)
            print(f"[INFO] 相册统计: 有文本的消息 {text_count} 条, 有媒体的消息 {media_count} 条")
        else:
            print(f"[WARN] 无法获取相册 {grouped_id} 的消息")
            # 返回至少包含原始消息的列表
            if original_msg_id:
                try:
                    msg = await user_client.get_messages(chat_id, ids=original_msg_id)
                    if msg:
                        album_messages = [msg]
                        print(f"[INFO] 返回原始消息作为相册")
                except:
                    pass
        
        return album_messages
    except Exception as e:
        print(f"[ERROR] 获取相册消息失败: {e}")
        import traceback
        traceback.print_exc()
        return []
        
# ============================================================
# 重新发送相册消息 - 简单直接版（失败则跳过）
# ============================================================
async def resend_album_message(user_client, target_chat_id, msg, filter_buttons, filter_links, global_additional_text):
    """重新发送相册消息 - 确保完整转发"""
    try:
        print(f"[INFO] 开始处理相册消息，grouped_id: {msg.grouped_id}, 原始消息ID: {msg.id}")
        
        # 1. 获取相册所有消息
        album_messages = await get_album_messages(user_client, msg.chat_id, msg.grouped_id, msg.id)
        
        if not album_messages:
            print(f"[ERROR] 无法获取相册消息，尝试获取单个相册消息")
            # 至少发送当前消息
            album_messages = [msg]
        
        print(f"[INFO] 找到相册，包含 {len(album_messages)} 条消息")
        
        # 2. 收集所有媒体和文案 - 修复文本收集逻辑
        all_text_parts = []
        media_items = []
        
        # 先收集所有有文本的消息，确保不丢失文本
        text_only_msgs = []
        
        for album_msg in album_messages:
            try:
                # 收集文本
                if album_msg.message and album_msg.message.strip():
                    all_text_parts.append(album_msg.message.strip())
                    print(f"[INFO] 找到文本消息: {album_msg.id} - 文本长度: {len(album_msg.message)}")
                    # 如果这个消息有媒体，也收集媒体
                    if album_msg.media:
                        media_info = get_media_info(album_msg)
                        if media_info and media_info['media']:
                            media_items.append({
                                'media': media_info['media'],
                                'text': album_msg.message or ''
                            })
                            print(f"[INFO] 添加媒体: {media_info['type']}, 带有文本")
                    else:
                        # 只有文本没有媒体的消息
                        text_only_msgs.append(album_msg)
                else:
                    # 只有媒体的消息
                    if album_msg.media:
                        media_info = get_media_info(album_msg)
                        if media_info and media_info['media']:
                            media_items.append({
                                'media': media_info['media'],
                                'text': ''  # 没有文本
                            })
                            print(f"[INFO] 添加媒体: {media_info['type']}, 无文本")
                print(f"[INFO] 处理相册消息 {album_msg.id}: 有媒体={album_msg.media is not None}, 有文本={album_msg.message is not None and album_msg.message.strip() != ''}")
            except Exception as e:
                print(f"[ERROR] 处理相册消息 {album_msg.id} 失败: {e}")
        
        print(f"[INFO] 相册分析完成: 总共 {len(album_messages)} 条消息, 文本消息 {len(all_text_parts)} 条, 媒体消息 {len(media_items)} 个, 纯文本消息 {len(text_only_msgs)} 条")
        
        # 3. 处理标题 - 合并所有文本
        album_caption = ""
        if all_text_parts:
            # 如果有多个文本，合并它们
            album_caption = "\n\n".join(all_text_parts)
            print(f"[INFO] 相册标题合并完成: {len(album_caption)} 字符")
        
        # 如果没有媒体但有文案，先发送文案
        if not media_items and text_only_msgs:
            print(f"[INFO] 相册没有媒体，只有文本，发送纯文本")
            combined_text = "\n\n".join([msg.message.strip() for msg in text_only_msgs if msg.message and msg.message.strip()])
            from utils import add_global_text_to_message
            final_text = add_global_text_to_message(combined_text, global_additional_text, filter_links)
            
            # 分割过长的文本
            from utils import split_text_for_media
            first_part, remaining_parts = split_text_for_media(final_text, max_caption_length=4096)
            
            if first_part.strip():
                await user_client.send_message(target_chat_id, first_part)
            
            for part in remaining_parts:
                if part.strip():
                    await user_client.send_message(target_chat_id, part)
                    await asyncio.sleep(0.3)
            return True
        
        if not media_items:
            print(f"[ERROR] 相册中没有有效媒体")
            return False
        
        print(f"[INFO] 准备发送相册，包含 {len(media_items)} 个媒体")
        
        # 4. 处理标题和全局文案
        from utils import add_global_text_to_message, split_text_for_media
        combined_text = add_global_text_to_message(album_caption, global_additional_text, filter_links)
        media_caption, extra_texts = split_text_for_media(combined_text)
        
        print(f"[INFO] 相册标题处理完成: 媒体标题 {len(media_caption)} 字符, 额外文本 {len(extra_texts)} 条")
        
        # 5. 准备媒体对象
        media_objects = []
        for item in media_items:
            try:
                # 确保媒体对象有效
                if hasattr(item['media'], '_unwrapped'):
                    media_objects.append(item['media']._unwrapped())
                else:
                    media_objects.append(item['media'])
            except Exception as e:
                print(f"[ERROR] 准备媒体对象失败: {e}")
                # 尝试直接添加
                media_objects.append(item['media'])
        
        # 6. 发送相册（带标题）
        try:
            print(f"[INFO] 发送相册到 {target_chat_id}，包含 {len(media_objects)} 个媒体，标题: {'有' if media_caption else '无'}")
            
            # 使用 send_file 发送相册
            await user_client.send_file(
                target_chat_id,
                media_objects,
                caption=media_caption if media_caption else None,
                force_document=False,
                allow_cache=False
            )
            
            print(f"[INFO] 相册发送成功")
            
        except Exception as e:
            print(f"[ERROR] 发送相册失败: {e}")
            
            # 尝试逐个发送媒体作为备选方案
            print(f"[INFO] 尝试逐个发送媒体...")
            for i, media_obj in enumerate(media_objects):
                try:
                    if i == 0 and media_caption:
                        # 第一个媒体带标题
                        await user_client.send_file(
                            target_chat_id,
                            media_obj,
                            caption=media_caption,
                            force_document=False
                        )
                    else:
                        # 后续媒体不带标题
                        await user_client.send_file(
                            target_chat_id,
                            media_obj,
                            force_document=False
                        )
                    await asyncio.sleep(0.5)  # 避免发送过快
                except Exception as send_error:
                    print(f"[ERROR] 发送第 {i+1} 个媒体失败: {send_error}")
        
        # 7. 发送剩余文本（如果有）
        if extra_texts:
            print(f"[INFO] 发送 {len(extra_texts)} 条额外文本")
            for i, text_part in enumerate(extra_texts):
                if text_part.strip():
                    await user_client.send_message(target_chat_id, text_part)
                    if i < len(extra_texts) - 1:
                        await asyncio.sleep(0.3)
        
        return True
        
    except Exception as e:
        print(f"[ERROR] 发送相册消息失败: {e}")
        import traceback
        traceback.print_exc()
        
        # 最后尝试：发送单条消息
        print(f"[INFO] 尝试回退到单消息处理")
        return await resend_single_message(user_client, target_chat_id, msg, filter_buttons, filter_links, global_additional_text)

# ============================================================
# 重新发送单条消息 - 简单直接版（失败则跳过）
# ============================================================
async def resend_single_message(user_client, target_chat_id, msg, filter_buttons, filter_links, global_additional_text):
    """重新发送单条消息 - 失败则跳过，不重试也不发送文本"""
    try:
        msg_text = msg.message or ""
        
        # 新增：获取用户的关键词配置
        from shared import get_user_config
        user_config = get_user_config(str(target_chat_id))
        delete_keywords = user_config.get("delete_keywords", [])
        filter_keywords = user_config.get("filter_keywords", [])
        
        # 新增：应用关键词过滤
        from utils import apply_keyword_filters
        filtered_text = apply_keyword_filters(msg_text, delete_keywords, filter_keywords)
        
        # 如果文本被过滤掉（返回None），则跳过转发
        if filtered_text is None:
            print(f"[跳过] 消息包含过滤关键词，跳过转发")
            return False
        
        # 使用过滤后的文本
        msg_text = filtered_text
        
        # 1. 纯文本消息
        if not msg.media:
            from utils import add_global_text_to_message
            combined_text = add_global_text_to_message(msg_text, global_additional_text, filter_links, is_media=False)
            
            # 如果文本过长，分割发送
            if len(combined_text) <= 4096:
                await user_client.send_message(target_chat_id, combined_text)
                return True
            else:
                # 分割长文本
                from utils import split_text_for_media
                first_part, remaining_parts = split_text_for_media(combined_text, max_caption_length=4096)
                
                # 检查分割后的文本是否为空
                if first_part.strip():
                    await user_client.send_message(target_chat_id, first_part)
                
                # 发送剩余部分
                for part in remaining_parts:
                    if part.strip():  # 只发送非空文本
                        await user_client.send_message(target_chat_id, part)
                        await asyncio.sleep(0.3)
                
                return True
        
        # 2. 媒体消息
        from utils import add_global_text_to_message, split_text_for_media
        combined_text = add_global_text_to_message(msg_text, global_additional_text, filter_links, is_media=True)
        
        # 分割文本：第一部分作为媒体标题，剩余部分作为独立消息
        media_caption, extra_texts = split_text_for_media(combined_text)
        
        # 发送媒体消息（带第一部分文本）
        await user_client.send_file(
            target_chat_id,
            msg.media,
            caption=media_caption,
            force_document=False
        )
        
        # 发送剩余文本
        for i, text_part in enumerate(extra_texts):
            if text_part.strip():  # 只发送非空文本
                await user_client.send_message(target_chat_id, text_part)
                if i < len(extra_texts) - 1:
                    await asyncio.sleep(0.3)
        
        return True
        
    except Exception as e:
        print(f"[ERROR] 发送消息失败: {e}")
        return False

# ============================================================
# 重新发送消息（统一入口）
# ============================================================
async def resend_message(target_chat_id, msg, user_client, filter_buttons, filter_links, global_additional_text):
    """
    重新发送消息的入口函数
    处理相册消息和单条消息的统一入口
    """
    try:
        # 检查是否为相册消息
        if hasattr(msg, 'grouped_id') and msg.grouped_id:
            print(f"[INFO] 检测到相册消息，grouped_id: {msg.grouped_id}")
            return await resend_album_message(user_client, target_chat_id, msg, filter_buttons, filter_links, global_additional_text)
        else:
            print(f"[INFO] 单条消息处理，消息ID: {msg.id}")
            return await resend_single_message(user_client, target_chat_id, msg, filter_buttons, filter_links, global_additional_text)

    except Exception as e:
        print(f"[ERROR] 转发消息 {msg.id} 失败: {e}")
        import traceback
        traceback.print_exc()
        
        # 尝试最基本的方式转发
        try:
            print(f"[INFO] 尝试基本转发方式...")
            if msg.media:
                await user_client.send_file(target_chat_id, msg.media)
            else:
                await user_client.send_message(target_chat_id, msg.message or "")
            return True
        except:
            return False

# ============================================================
# 定时任务：循环转发 - 修改为支持用户独立
# ============================================================
async def schedule_forward(target_chat_id, user_client, bot_client, channels_to_collect, active_target_channels, global_additional_text, filter_buttons, filter_links, realtime_collecting_config, user_private_id=None):
    """支持用户独立的转发任务"""
    # 初始化变量
    completion_msg = None
    user_id = str(target_chat_id)
    
    # 如果没有提供用户私聊ID，使用目标聊天ID作为回退
    if user_private_id is None:
        user_private_id = target_chat_id
    
    # 过滤掉没有目标频道的频道
    filtered_channels = {}
    for channel_link, channel_data in channels_to_collect.items():
        if channel_data.get("target_channels"):
            filtered_channels[channel_link] = channel_data
        else:
            print(f"[INFO] 用户 {user_id}: 跳过频道 {channel_link}，因为没有设置目标频道")
    
    if not filtered_channels:
        print(f"[ERROR] 用户 {user_id}: 没有需要转发的频道（所有频道都没有设置目标频道）")
        
        # 发送错误消息到用户私聊
        try:
            error_msg = await bot_client.send_message(
                user_private_id, 
                "❌ **转发任务启动失败**\n\n"
                "所有采集频道都没有设置目标频道，无法启动转发。\n"
                "请先为采集频道设置目标频道。"
            )
            
            # 30秒后自动删除这条错误通知
            asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, error_msg, 30))
            
        except Exception as e:
            print(f"[ERROR] 发送错误消息到用户 {user_private_id} 失败: {e}")
        
        return
    
    # 从保存的进度恢复 - 使用用户ID作为键
    user_progress = load_user_progress(user_id)  # 使用兼容格式加载进度
    
    # 获取用户的进度（只针对过滤后的频道）
    channel_indices = user_progress.get("channel_indices", {})
    
    # 关键修复：确保所有频道都有索引记录（只针对过滤后的频道）
    for channel_link in filtered_channels.keys():
        if channel_link not in channel_indices:
            channel_indices[channel_link] = 0
            print(f"[INFO] 用户 {user_id}: 为频道 {channel_link} 初始化索引为 0")
    
    print(f"[INFO] 用户 {user_id}: 恢复/初始化进度，当前索引: {channel_indices}")
    
    # 统计信息（只计算过滤后的频道）
    total_messages = sum(len(data["messages"]) for data in filtered_channels.values())
    forwarded_count = user_progress.get("forwarded_count", 0)
    
    print(f"[INFO] 用户 {user_id}: 开始/恢复转发任务，总共 {total_messages} 条消息，已转发 {forwarded_count} 条")
    
    # 内部函数：保存当前用户的进度
    def save_user_progress():
        try:
            # 加载所有进度
            all_progress = load_progress()
            # 更新当前用户的进度
            all_progress[user_id] = {
                "channel_indices": channel_indices,
                "forwarded_count": forwarded_count
            }
            # 保存进度
            save_progress(all_progress)
            return True
        except Exception as e:
            print(f"[ERROR] 保存用户 {user_id} 进度失败: {e}")
            return False
    
    # 检查活跃状态
    user_config_id = str(target_chat_id)
    user_config = get_user_config(user_config_id)
    is_active = user_config["active_target_channels"]
    
    if not is_active:
        print(f"[ERROR] 用户 {user_id}: 转发任务启动失败，活跃状态为 False")
        
        # 发送错误通知到用户私聊
        try:
            error_msg = await bot_client.send_message(
                user_private_id,
                f"❌ 转发任务启动失败\n"
                f"原因: 活跃状态为 False\n\n"
                f"💡 **解决方法:**\n"
                f"1. 使用 /stop 停止任务\n"
                f"2. 使用 /reset_progress 重置进度\n"
                f"3. 重新使用 /cjls 开始转发"
            )
            asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, error_msg, 30))
        except Exception as e:
            print(f"[WARN] 无法发送错误通知: {e}")
    
        return

    print(f"[DEBUG] 用户 {user_id}: 转发任务活跃状态: {is_active}")
    
    iteration_count = 0
    
    # 新增：记录每个频道最后转发时间
    channel_last_forward_time = {channel_link: 0 for channel_link in filtered_channels.keys()}
    
    # 转发间隔时间（秒） - 固定60秒
    FORWARD_INTERVAL = 60  # 强制每个频道每60秒发送一条
    
    print(f"[INFO] 用户 {user_id}: 转发间隔强制设置为 {FORWARD_INTERVAL} 秒，每个频道独立计时")
    
    # 记录已处理的相册ID，避免重复处理
    processed_grouped_ids = set()  # 存储已处理的相册 grouped_id
    processed_message_ids = set()  # 存储已处理的消息ID（用于确保不重复处理同一消息）
    
    while is_active:
        try:
            iteration_count += 1
            
            all_channels_empty = True
            has_forwarded_in_this_round = False  # 标记本轮是否转发了消息
            all_channels_waiting = True  # 标记所有频道是否都在等待中
            
            # 先检查所有频道是否都有消息要发送
            for channel_link, channel_data in filtered_channels.items():
                messages = channel_data["messages"]
                current_index = channel_indices.get(channel_link, 0)
                if current_index < len(messages):
                    all_channels_empty = False
                    break
            
            if all_channels_empty:
                print(f"[全部完成] 用户 {user_id}: 所有频道的消息都已转发完毕")
            
                try:
                    # 发送完成通知到用户私聊
                    completion_msg = await bot_client.send_message(
                        user_private_id, 
                        f"🎉 所有频道的消息都已转发完毕！\n总共转发了 {forwarded_count} 条消息"
                    )
                
                    # 30秒后自动删除这条完成通知
                    asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, completion_msg, 30))
                
                    print(f"[INFO] 用户 {user_id}: 已安排完成通知自动删除")
                
                except Exception as send_error:
                    print(f"[ERROR] 用户 {user_id}: 发送完成消息到私聊失败: {send_error}")
                    completion_msg = None
            
                # 保存最终进度 - 确保标记为已完成
                try:
                    # 对于每个频道，确保进度索引等于消息总数（标记为已完成）
                    for channel_link, channel_data in filtered_channels.items():
                        total_messages_in_channel = len(channel_data["messages"])
                        if total_messages_in_channel > 0:
                            # 将进度设置为消息总数，表示已完成
                            channel_indices[channel_link] = total_messages_in_channel
                
                    # 保存最终进度
                    if save_user_progress():
                        print(f"[INFO] 用户 {user_id}: 已保存最终完成状态: {channel_indices}")
                
                except Exception as save_error:
                    print(f"[ERROR] 用户 {user_id}: 保存最终完成状态失败: {save_error}")
            
                # 清除活跃状态
                update_user_config(user_id, active_target_channels=False)
                
                print(f"[INFO] 用户 {user_id}: 转发任务完成，已清除活跃状态")
                break
            
            # 如果还有消息需要转发
            for channel_link, channel_data in filtered_channels.items():
                messages = channel_data["messages"]
                current_index = channel_indices.get(channel_link, 0)
                
                # 如果这个频道没有更多消息，跳过
                if current_index >= len(messages):
                    continue
                
                # 强制等待检查：必须距离上次转发至少60秒
                current_time = time.time()
                last_time = channel_last_forward_time.get(channel_link, 0)
                time_since_last = current_time - last_time
                
                if last_time > 0 and time_since_last < FORWARD_INTERVAL:
                    # 需要等待
                    wait_needed = FORWARD_INTERVAL - time_since_last
                    print(f"[强制等待] 用户 {user_id}: {channel_link} 需要等待 {int(wait_needed)} 秒")
                    # 设置所有频道都在等待
                    all_channels_waiting = True
                    continue
                
                # 可以发送消息
                all_channels_waiting = False
                msg = messages[current_index]
                
                # 检查消息是否已经处理过
                if msg.id in processed_message_ids:
                    print(f"[跳过] 用户 {user_id}: 消息 {msg.id} 已处理过，跳过")
                    if channel_link not in channel_indices:
                        channel_indices[channel_link] = 0
                    channel_indices[channel_link] += 1
                    
                    # 即使跳过也要记录时间，避免快速跳过
                    channel_last_forward_time[channel_link] = time.time()
                    
                    if save_user_progress():
                        print(f"[INFO] 用户 {user_id}: 已保存跳过已处理消息的进度")
                    continue
                
                # 检查消息是否属于已经处理过的相册
                grouped_id = getattr(msg, 'grouped_id', None)
                if grouped_id and grouped_id in processed_grouped_ids:
                    print(f"[跳过] 用户 {user_id}: 跳过已处理的相册消息，grouped_id: {grouped_id}, 消息ID: {msg.id}")
                    # 标记这个消息已处理
                    processed_message_ids.add(msg.id)
                    
                    # 关键修复：确保键存在
                    if channel_link not in channel_indices:
                        channel_indices[channel_link] = 0
                    channel_indices[channel_link] += 1
                    
                    # 即使跳过也要记录时间
                    channel_last_forward_time[channel_link] = time.time()
                    
                    # 立即保存进度
                    if save_user_progress():
                        print(f"[INFO] 用户 {user_id}: 已保存跳过相册消息的进度")
                    
                    continue
                
                # 检查是否开启了按钮过滤并且消息有按钮
                if filter_buttons and hasattr(msg, 'reply_markup') and msg.reply_markup:
                    print(f"[跳过] 用户 {user_id}: 过滤按钮消息，跳过消息 {current_index + 1}")
                    # 标记这个消息已处理
                    processed_message_ids.add(msg.id)
                    
                    # 关键修复：确保键存在
                    if channel_link not in channel_indices:
                        channel_indices[channel_link] = 0
                    channel_indices[channel_link] += 1
                    
                    # 即使跳过也要记录时间
                    channel_last_forward_time[channel_link] = time.time()
                    
                    # 立即保存进度
                    if save_user_progress():
                        print(f"[INFO] 用户 {user_id}: 已保存跳过按钮消息的进度")
                    
                    continue
                
                # 获取该频道的目标频道列表
                channel_targets = channel_data.get("target_channels", [])
                
                # 如果没有指定目标频道，使用当前群组
                if not channel_targets:
                    channel_targets = [{"link": str(target_chat_id)}]
                
                # 获取频道显示名称
                channel_display = channel_data.get("display_name", channel_link)
                
                # 检查消息类型
                if grouped_id:
                    # 这是相册消息，需要特殊处理
                    print(f"[开始转发] 用户 {user_id}: {channel_display} - 相册消息 到 {len(channel_targets)} 个目标频道, grouped_id: {grouped_id}")
                    
                    try:
                        success_count_per_target = 0
                        
                        # 转发到每个目标频道
                        for target_info in channel_targets:
                            target_channel = target_info["link"]
                            
                            try:
                                # 将target_channel转换为整数（如果是数字）
                                try:
                                    target_chat_id_int = int(target_channel)
                                except ValueError:
                                    # 如果不是数字，可能是链接或用户名
                                    target_chat_id_int = target_channel
                                
                                # 转发相册消息
                                success = await resend_album_message(
                                    user_client, target_chat_id_int, msg, 
                                    filter_buttons, filter_links, global_additional_text
                                )
                                
                                if success:
                                    success_count_per_target += 1
                                    print(f"[转发成功] 用户 {user_id}: {channel_display} -> {target_channel} (相册)")
                                else:
                                    print(f"[转发失败] 用户 {user_id}: {channel_display} -> {target_channel} (相册)")
                                
                                # 每个目标频道之间等待0.5秒
                                await asyncio.sleep(0.5)
                                
                            except Exception as target_error:
                                print(f"[ERROR] 用户 {user_id}: 转发到目标频道 {target_channel} 失败: {target_error}")
                        
                        # 如果至少有一个目标频道转发成功
                        if success_count_per_target > 0:
                            # 标记这个相册已经处理过
                            processed_grouped_ids.add(grouped_id)
                            
                            # 查找相册中的所有消息并标记为已处理
                            for i in range(current_index, len(messages)):
                                next_msg = messages[i]
                                next_grouped_id = getattr(next_msg, 'grouped_id', None)
                                
                                if next_grouped_id == grouped_id:
                                    processed_message_ids.add(next_msg.id)
                                    print(f"[标记] 用户 {user_id}: 标记相册消息 {next_msg.id} 为已处理")
                                else:
                                    break
                            
                            forwarded_count += 1  # 相册算作一条消息
                            has_forwarded_in_this_round = True
                            
                            # 计算相册中有多少条消息并跳过它们
                            album_count = 0
                            for i in range(current_index, len(messages)):
                                next_msg = messages[i]
                                next_grouped_id = getattr(next_msg, 'grouped_id', None)
                                
                                if next_grouped_id == grouped_id:
                                    album_count += 1
                                else:
                                    break
                            
                            print(f"[INFO] 用户 {user_id}: 相册包含 {album_count} 条消息")
                            
                            # 关键修复：确保键存在
                            if channel_link not in channel_indices:
                                channel_indices[channel_link] = 0
                            # 跳过相册中的所有消息
                            channel_indices[channel_link] += album_count
                            
                            # 更新该频道的最后转发时间
                            channel_last_forward_time[channel_link] = time.time()
                            print(f"[时间记录] 用户 {user_id}: 频道 {channel_link} 最后转发时间更新为: {time.ctime(channel_last_forward_time[channel_link])}")
                            
                            # 每转发10条消息保存一次进度
                            if forwarded_count % 10 == 0:
                                if save_user_progress():
                                    print(f"[INFO] 用户 {user_id}: 已保存进度")
                            
                            print(f"[转发完成] 用户 {user_id}: {channel_display} - 成功转发相册到 {success_count_per_target}/{len(channel_targets)} 个目标频道")
                        else:
                            print(f"[全部失败] 用户 {user_id}: {channel_display} - 所有目标频道转发失败，跳过此相册")
                            
                            # 转发失败，也标记相册已处理，避免重复尝试
                            processed_grouped_ids.add(grouped_id)
                            
                            # 计算相册中有多少条消息并跳过它们
                            album_count = 0
                            for i in range(current_index, len(messages)):
                                next_msg = messages[i]
                                next_grouped_id = getattr(next_msg, 'grouped_id', None)
                                
                                if next_grouped_id == grouped_id:
                                    album_count += 1
                                    processed_message_ids.add(next_msg.id)
                                else:
                                    break
                            
                            # 转发失败，跳过整个相册并保存进度
                            if channel_link not in channel_indices:
                                channel_indices[channel_link] = 0
                            channel_indices[channel_link] += album_count
                            
                            # 即使失败也要记录时间
                            channel_last_forward_time[channel_link] = time.time()
                            
                            # 失败时立即保存进度
                            if save_user_progress():
                                print(f"[INFO] 用户 {user_id}: 已保存失败跳过进度")
                    
                    except Exception as send_error:
                        print(f"[ERROR] 用户 {user_id}: 转发相册时发生异常: {send_error}")
                        # 即使发生异常，也标记相册已处理并跳过
                        processed_grouped_ids.add(grouped_id)
                        processed_message_ids.add(msg.id)
                        
                        # 尝试跳过至少一条消息
                        if channel_link not in channel_indices:
                            channel_indices[channel_link] = 0
                        channel_indices[channel_link] += 1
                        
                        # 记录时间
                        channel_last_forward_time[channel_link] = time.time()
                        
                        if save_user_progress():
                            print(f"[INFO] 用户 {user_id}: 已保存异常跳过进度")
                
                else:
                    # 单条消息（非相册）的处理逻辑
                    msg_type = "文本"
                    if msg.media:
                        if hasattr(msg.media, 'photo'):
                            msg_type = "图片"
                        elif hasattr(msg.media, 'document'):
                            doc = msg.media.document
                            if doc and hasattr(doc, 'mime_type'):
                                if 'video' in doc.mime_type:
                                    msg_type = "视频"
                                elif 'audio' in doc.mime_type:
                                    msg_type = "音频"
                                else:
                                    msg_type = "文件"
                    
                    print(f"[开始转发] 用户 {user_id}: {channel_display} - {msg_type}消息 到 {len(channel_targets)} 个目标频道")
                    
                    try:
                        success_count_per_target = 0
                        
                        # 转发到每个目标频道
                        for target_info in channel_targets:
                            target_channel = target_info["link"]
                            
                            try:
                                # 将target_channel转换为整数（如果是数字）
                                try:
                                    target_chat_id_int = int(target_channel)
                                except ValueError:
                                    # 如果不是数字，可能是链接或用户名
                                    target_chat_id_int = target_channel
                                
                                success = await resend_single_message(
                                    user_client, target_chat_id_int, msg, 
                                    filter_buttons, filter_links, global_additional_text
                                )
                                
                                if success:
                                    success_count_per_target += 1
                                    print(f"[转发成功] 用户 {user_id}: {channel_display} -> {target_channel}")
                                else:
                                    print(f"[转发失败] 用户 {user_id}: {channel_display} -> {target_channel}")
                                
                                # 每个目标频道之间等待0.5秒
                                await asyncio.sleep(0.5)
                                
                            except Exception as target_error:
                                print(f"[ERROR] 用户 {user_id}: 转发到目标频道 {target_channel} 失败: {target_error}")
                        
                        # 如果至少有一个目标频道转发成功
                        if success_count_per_target > 0:
                            # 标记这个消息已处理
                            processed_message_ids.add(msg.id)
                            
                            forwarded_count += 1
                            has_forwarded_in_this_round = True
                            # 关键修复：确保键存在
                            if channel_link not in channel_indices:
                                channel_indices[channel_link] = 0
                            channel_indices[channel_link] += 1
                            
                            # 更新该频道的最后转发时间
                            channel_last_forward_time[channel_link] = time.time()
                            print(f"[时间记录] 用户 {user_id}: 频道 {channel_link} 最后转发时间更新为: {time.ctime(channel_last_forward_time[channel_link])}")
                            
                            # 每转发10条消息保存一次进度
                            if forwarded_count % 10 == 0:
                                if save_user_progress():
                                    print(f"[INFO] 用户 {user_id}: 已保存进度")
                            
                            print(f"[转发完成] 用户 {user_id}: {channel_display} - 成功转发到 {success_count_per_target}/{len(channel_targets)} 个目标频道")
                        else:
                            print(f"[全部失败] 用户 {user_id}: {channel_display} - 所有目标频道转发失败，跳过此条消息")
                            
                            # 标记这个消息已处理（即使失败也标记，避免重复尝试）
                            processed_message_ids.add(msg.id)
                            
                            # 转发失败，跳过当前消息并保存进度
                            if channel_link not in channel_indices:
                                channel_indices[channel_link] = 0
                            channel_indices[channel_link] += 1
                            
                            # 即使失败也要记录时间
                            channel_last_forward_time[channel_link] = time.time()
                            
                            # 失败时立即保存进度，确保跳过这条消息
                            if save_user_progress():
                                print(f"[INFO] 用户 {user_id}: 已保存失败跳过进度")
                    
                    except Exception as send_error:
                        print(f"[ERROR] 用户 {user_id}: 转发消息时发生异常: {send_error}")
                        # 即使发生异常，也跳过这条消息
                        if channel_link not in channel_indices:
                            channel_indices[channel_link] = 0
                        channel_indices[channel_link] += 1
                        # 标记这个消息已处理
                        processed_message_ids.add(msg.id)
                        # 记录时间
                        channel_last_forward_time[channel_link] = time.time()
                        if save_user_progress():
                            print(f"[INFO] 用户 {user_id}: 已保存异常跳过进度")
                
                # 单条消息或相册转发后保存进度
                if not save_user_progress():
                    print(f"[WARN] 用户 {user_id}: 保存进度失败")
                
                # 本轮只转发一条消息，然后退出循环等待下一轮
                has_forwarded_in_this_round = True
                break
            
            # 如果所有频道都在等待中，等待最短等待时间
            if all_channels_waiting and not has_forwarded_in_this_round:
                # 计算最短等待时间
                current_time = time.time()
                min_wait_time = FORWARD_INTERVAL
                
                for channel_link in filtered_channels.keys():
                    last_time = channel_last_forward_time.get(channel_link, 0)
                    if last_time > 0:
                        wait_needed = FORWARD_INTERVAL - (current_time - last_time)
                        if wait_needed > 0 and wait_needed < min_wait_time:
                            min_wait_time = wait_needed
                
                # 等待最短的剩余时间（至少5秒）
                wait_time = max(min_wait_time, 5)
                print(f"[所有频道等待] 用户 {user_id}: 所有频道都在等待中，等待 {int(wait_time)} 秒")
                await asyncio.sleep(wait_time)
            elif not has_forwarded_in_this_round and not all_channels_empty:
                # 没有转发任何消息，但还有消息需要转发（可能是因为所有频道都在等待）
                await asyncio.sleep(5)
            
            # 每轮循环结束后检查活跃状态
            user_config = get_user_config(user_config_id)
            is_active = user_config["active_target_channels"]
            
        except Exception as e:
            print(f"[ERROR] 用户 {user_id}: 转发任务异常: {e}")
            import traceback
            traceback.print_exc()
            
            # 发送异常反馈到用户私聊界面
            try:
                error_message = "⚠️ **转发任务异常报告**\n\n"
                error_message += f"**错误详情**: {str(e)[:200]}\n\n"
                
                # 添加进度信息
                current_channels = []
                for channel_link, channel_data in filtered_channels.items():
                    current_index = channel_indices.get(channel_link, 0)
                    total_messages_in_channel = len(channel_data["messages"])
                    if current_index < total_messages_in_channel:
                        channel_display = channel_data.get("display_name", channel_link)
                        remaining = total_messages_in_channel - current_index
                        current_channels.append(f"• {channel_display} (剩余{remaining}条)")
                
                if current_channels:
                    error_message += "**当前处理中的频道**:\n"
                    error_message += "\n".join(current_channels[:3])  # 最多显示3个频道
                    if len(current_channels) > 3:
                        error_message += f"\n...等 {len(current_channels) - 3} 个频道"
                
                error_message += f"\n\n**已转发**: {forwarded_count} 条消息"
                
                # 发送异常报告到用户私聊界面
                error_msg = await bot_client.send_message(
                    user_private_id,
                    error_message,
                    parse_mode='markdown'
                )
                
                # 30秒后自动删除异常报告
                asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, error_msg, 30))
                
            except Exception as send_error:
                print(f"[ERROR] 用户 {user_id}: 无法发送异常报告到私聊: {send_error}")
            
            await asyncio.sleep(5)


# ============================================================
# 恢复中断的任务
# ============================================================
async def restore_interrupted_tasks(bot_client, user_client):
    """程序重启后，恢复之前未完成的采集转发任务"""
    try:
        print("[INFO] 检查需要恢复的任务...")
        
        # 加载保存的配置和进度
        from config import load_config, load_progress
        saved_config = load_config()
        saved_progress = load_progress()
        
        # 1. 恢复采集频道列表
        saved_channels = saved_config.get("channels", {})
        
        # 遍历所有用户的配置
        for user_id_str in saved_channels:
            try:
                user_id = int(user_id_str)
                user_config = get_user_config(user_id_str)
                
                # 检查活跃的任务
                if user_config["active_target_channels"]:
                    # 检查是否有未完成任务
                    user_progress = saved_progress.get(user_id_str, {})
                    channel_indices = user_progress.get("channel_indices", {})
                    
                    has_unfinished_tasks = False
                    for channel_link, channel_data in user_config["channels_to_collect"].items():
                        total_messages = len(channel_data["messages"])
                        current_index = channel_indices.get(channel_link, 0)
                        
                        # 如果没有消息或进度小于总数，说明有未完成的任务
                        if total_messages == 0 or current_index < total_messages:
                            has_unfinished_tasks = True
                            break
                    
                    if has_unfinished_tasks:
                        # 如果频道消息为空，需要重新采集
                        channels_to_fetch = []
                        for channel_link, channel_data in user_config["channels_to_collect"].items():
                            if not channel_data["messages"]:
                                channels_to_fetch.append(channel_link)
                        
                        if channels_to_fetch:
                            print(f"[INFO] 用户 {user_id_str}: 需要重新采集 {len(channels_to_fetch)} 个频道的消息")
                            # 启动采集任务
                            asyncio.create_task(fetch_channels_and_start(
                                user_id, 
                                channels_to_fetch, 
                                user_client, 
                                bot_client, 
                                user_config["channels_to_collect"], 
                                user_config["active_target_channels"],
                                user_config["global_additional_text"], 
                                user_config["filter_buttons"], 
                                user_config["filter_links"], 
                                user_config["realtime_collecting_config"]
                            ))
                        else:
                            # 直接启动转发任务
                            asyncio.create_task(schedule_forward(
                                user_id, 
                                user_client, 
                                bot_client, 
                                user_config["channels_to_collect"], 
                                user_config["active_target_channels"],
                                user_config["global_additional_text"], 
                                user_config["filter_buttons"], 
                                user_config["filter_links"], 
                                user_config["realtime_collecting_config"]
                            ))
                        
                        print(f"[恢复] 用户 {user_id_str} 的未完成转发任务")
                    else:
                        # 所有任务已完成，不恢复
                        update_user_config(user_id_str, active_target_channels=False)
                        print(f"[跳过] 用户 {user_id_str} 的所有转发任务已完成")
                        
            except ValueError:
                continue
        
        # 2. 恢复实时采集任务
        realtime_config = saved_config.get("realtime_collecting_config", {})
        
        if realtime_config:
            print(f"[INFO] 恢复实时采集配置: {len(realtime_config)} 个用户的实时采集任务")
            
            # 发送恢复通知到每个有实时采集任务的用户
            for user_id_str, channels in realtime_config.items():
                if not channels:
                    continue
                    
                try:
                    user_id = int(user_id_str)
                    channel_count = len(channels)
                    
                    # 发送恢复通知
                    notice_msg = await bot_client.send_message(
                        user_id,
                        f"📡 程序重启后实时采集已恢复\n"
                        f"✅ 正在监听 {channel_count} 个频道的实时消息\n"
                        f"使用 /sscj_status 查看详细状态"
                    )
                    
                    # 30秒后自动删除恢复通知
                    from utils import delete_messages_after_delay
                    asyncio.create_task(delete_messages_after_delay(user_client, bot_client, None, notice_msg, 30))
                    
                    print(f"[恢复] 已恢复用户 {user_id_str} 的实时采集任务，监听 {channel_count} 个频道")
                    
                except ValueError:
                    continue
                except Exception as e:
                    print(f"[WARN] 无法发送实时采集恢复通知到用户 {user_id_str}: {e}")
        else:
            print("[INFO] 没有需要恢复的实时采集任务")
            
        print("[INFO] 任务恢复完成")
            
    except Exception as e:
        print(f"[ERROR] 恢复任务失败: {e}")
        import traceback
        traceback.print_exc()
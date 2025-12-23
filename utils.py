# utils.py
import asyncio
import re
from telethon.tl.types import (
    MessageMediaPhoto, 
    MessageMediaDocument, 
    MessageMediaWebPage,
    Document,
    Photo
)

# ============================================================
# 辅助函数：30秒后删除消息
# ============================================================
async def delete_messages_after_delay(user_client, bot_client, user_msg, bot_msg, delay=30):
    """30秒后删除用户指令和机器人回复"""
    await asyncio.sleep(delay)
    
    try:
        # 删除机器人回复
        if bot_msg:
            try:
                # 先尝试用 bot_client 删除
                await bot_msg.delete()
            except:
                # 如果失败，尝试用 user_client 删除
                try:
                    await user_client.delete_messages(bot_msg.chat_id, [bot_msg.id])
                except:
                    print(f"[WARN] 无法删除机器人消息: 消息ID {bot_msg.id}")
    except Exception as e:
        print(f"[WARN] 删除机器人消息失败: {e}")
    
    try:
        # 删除用户指令
        if user_msg:
            await user_msg.delete()
    except Exception as e:
        print(f"[WARN] 删除用户消息失败: {e}")

# ============================================================
# 辅助函数：获取媒体详细信息和类型
# ============================================================
def get_media_info(message):
    """获取媒体的详细信息和类型（用于优化发送参数）"""
    if not message or not hasattr(message, 'media') or not message.media:
        return None
    
    media_info = {
        'type': 'unknown',
        'media': message.media,
        'text': message.message or '',
        'file_size': 0,
        'mime_type': None,
        'is_photo': False,
        'is_video': False,
        'is_document': False,
        'is_gif': False
    }
    
    # 识别图片
    if hasattr(message.media, 'photo'):
        media_info['type'] = 'photo'
        media_info['is_photo'] = True
    
    # 识别文档（视频、文件等）
    elif hasattr(message.media, 'document'):
        doc = message.media.document
        media_info['is_document'] = True
        
        if hasattr(doc, 'mime_type') and doc.mime_type:
            media_info['mime_type'] = doc.mime_type
            
            if 'video' in doc.mime_type:
                media_info['type'] = 'video'
                media_info['is_video'] = True
                
                # 检查是否为GIF
                if 'gif' in doc.mime_type or 'image/gif' in doc.mime_type:
                    media_info['type'] = 'gif'
                    media_info['is_gif'] = True
            elif 'image' in doc.mime_type:
                media_info['type'] = 'image'
                media_info['is_photo'] = True
            elif 'audio' in doc.mime_type:
                media_info['type'] = 'audio'
            else:
                media_info['type'] = 'document'
        
        # 获取文件大小
        if hasattr(doc, 'size'):
            media_info['file_size'] = doc.size
    
    return media_info

# ============================================================
# 过滤文本中的链接和@用户名
# ============================================================
def filter_text_links(text):
    """过滤文本中的链接、超链接和@用户名"""
    if not text:
        return text
    
    # 过滤普通链接
    text = re.sub(r'https?://\S+', '', text)
    
    # 过滤Telegram的t.me链接
    text = re.sub(r't\.me/\S+', '', text)
    
    # 过滤超链接 [text](url) 格式
    text = re.sub(r'\[.*?\]\(https?://.*?\)', '', text)
    
    # 过滤@用户名
    text = re.sub(r'@\w+', '', text)
    
    # 清理多余的空格和换行
    text = re.sub(r'\n\s*\n', '\n\n', text)  # 多个空行合并为一个空行
    text = re.sub(r'[ \t]+', ' ', text)       # 多个空格合并为一个空格
    
    return text.strip()

# ============================================================
# 添加全局文案到消息文本（包含链接过滤）
# ============================================================
def add_global_text_to_message(original_text, global_additional_text, filter_links, is_media=False):
    """将全局文案添加到原始文本"""
    if not original_text and not global_additional_text:
        return ""
    
    # 如果开启了链接过滤，先过滤原始文本
    if filter_links and original_text:
        filtered_text = filter_text_links(original_text)
    else:
        filtered_text = original_text
    
    if not filtered_text and not global_additional_text:
        return ""
    
    if not filtered_text:
        final_text = global_additional_text
    elif not global_additional_text:
        final_text = filtered_text
    else:
        # 在原始文本后添加全局文案，用换行分隔
        final_text = f"{filtered_text}\n\n{global_additional_text}"
    
    # 根据是否是媒体消息进行长度截断
    max_length = 1024 if is_media else 4096
    if len(final_text) > max_length:
        # 截断文本，并添加省略号
        final_text = final_text[:max_length - 3] + "..."
    
    return final_text
    
# ============================================================
# 关键词过滤功能
# ============================================================
def apply_keyword_filters(text, delete_keywords, filter_keywords):
    """
    应用关键词过滤：
    1. 如果文本包含过滤关键词，返回 None（不转发）
    2. 否则，删除文本中的删除关键词
    """
    if not text:
        return text
    
    # 检查是否包含过滤关键词
    for keyword in filter_keywords:
        if keyword and keyword in text:
            print(f"[关键词过滤] 文本包含过滤关键词 '{keyword}'，跳过转发")
            return None
    
    # 删除文本中的删除关键词
    result = text
    for keyword in delete_keywords:
        if keyword:
            result = result.replace(keyword, "")
            print(f"[关键词删除] 从文本中删除关键词 '{keyword}'")
    
    # 清理多余的空格
    result = re.sub(r'\s+', ' ', result).strip()
    
    return result
    
# ============================================================
# 为媒体消息分割文本
# ============================================================
def split_text_for_media(combined_text, max_caption_length=1024):
    """
    为媒体消息分割文本：
    1. 第一部分（最多1024字符）作为媒体标题
    2. 剩余部分作为独立文本消息（会进一步分割成4096字符的块）
    """
    if len(combined_text) <= max_caption_length:
        return combined_text, []
    
    # 分割第一部分作为媒体标题（尽量不在单词中间切分）
    split_index = max_caption_length
    
    # 在max_caption_length附近找空格或换行分割
    space_index = combined_text[:max_caption_length].rfind(' ')
    newline_index = combined_text[:max_caption_length].rfind('\n')
    
    if space_index != -1 and space_index > max_caption_length * 0.8:
        split_index = space_index
    elif newline_index != -1 and newline_index > max_caption_length * 0.8:
        split_index = newline_index
    else:
        split_index = max_caption_length
    
    media_caption = combined_text[:split_index]
    remaining_text = combined_text[split_index:].lstrip()
    
    # 如果剩余文本为空，直接返回
    if not remaining_text.strip():
        return media_caption, []
    
    # 将剩余文本分割成不超过4096字符的消息
    text_messages = []
    while remaining_text:
        if len(remaining_text) <= 4096:
            text_messages.append(remaining_text)
            break
        
        # 在4096字符附近找合适的分割点
        split_point = 4096
        
        space_index = remaining_text[:4096].rfind(' ')
        newline_index = remaining_text[:4096].rfind('\n')
        
        if space_index != -1 and space_index > 4000:
            split_point = space_index
        elif newline_index != -1 and newline_index > 4000:
            split_point = newline_index
        
        text_messages.append(remaining_text[:split_point])
        remaining_text = remaining_text[split_point:].lstrip()
    
    print(f"[INFO] 文本分割完成: 媒体标题 {len(media_caption)} 字符, 剩余 {len(text_messages)} 条文本消息")
    return media_caption, text_messages

# ============================================================
# 分割长文本为多个消息
# ============================================================
def split_long_text(long_text, max_length=4096):
    """将长文本分割为多个不超过限制的消息"""
    if len(long_text) <= max_length:
        return [long_text]
    
    result = []
    current = ""
    
    # 按段落分割，保持可读性
    paragraphs = long_text.split('\n')
    
    for para in paragraphs:
        if not para.strip():
            continue
            
        # 如果当前段落本身就很长，按句子分割
        if len(para) > max_length:
            if current:
                result.append(current)
                current = ""
            
            # 按句子分割
            sentences = []
            current_sentence = ""
            for char in para:
                current_sentence += char
                if char in '.!?。！？' and len(current_sentence) > 50:
                    sentences.append(current_sentence)
                    current_sentence = ""
            
            if current_sentence:
                sentences.append(current_sentence)
            
            # 将句子组合成不超过限制的消息
            for sentence in sentences:
                if not current:
                    current = sentence
                elif len(current) + len(sentence) + 1 <= max_length:
                    current += " " + sentence
                else:
                    result.append(current)
                    current = sentence
        else:
            # 普通段落
            if not current:
                current = para
            elif len(current) + len(para) + 1 <= max_length:
                current += "\n" + para
            else:
                result.append(current)
                current = para
    
    if current:
        result.append(current)
    
    print(f"[INFO] 长文本已分割为 {len(result)} 条消息")
    return result

# ============================================================
# 智能处理媒体标题
# ============================================================
def smart_handle_caption_for_media(combined_text):
    """
    智能处理媒体标题：
    1. 如果标题不超过1024字符，直接使用
    2. 如果超过1024字符，返回空标题（避免发送失败），完整文本作为独立消息
    """
    if not combined_text:
        return "", []
    
    if len(combined_text) <= 1024:
        return combined_text, []
    
    # 标题过长，不设置媒体标题，完整文本将作为独立消息发送
    print(f"[警告] 标题过长 ({len(combined_text)} 字符)，将媒体标题留空，完整内容作为文本消息发送")
    return "", [combined_text]

# ============================================================
# 智能处理长文本
# ============================================================
def smart_handle_long_text(combined_text):
    """
    智能处理长文本：
    1. 如果不超过4096字符，直接返回
    2. 如果超过，分割为多个消息
    """
    if not combined_text:
        return [""]
    
    if len(combined_text) <= 4096:
        return [combined_text]
    
    # 分割长文本
    return split_long_text(combined_text)

# ============================================================
# 截断标题以确保不超过Telegram的限制
# ============================================================
def truncate_caption(caption, max_length=1024):
    """截断标题以确保不超过Telegram的限制"""
    if not caption:
        return caption
    
    if len(caption) <= max_length:
        return caption
    
    # 截断标题并添加省略号
    truncated = caption[:max_length - 3] + "..."
    print(f"[警告] 标题长度 {len(caption)} 字符超过限制，已截断为 {len(truncated)} 字符")
    return truncated

# ============================================================
# 为媒体消息准备标题
# ============================================================
def prepare_caption_for_media(original_text, global_additional_text, filter_links):
    """为媒体消息准备标题，确保不超过长度限制"""
    # 首先添加全局文案到原始文本
    combined_text = add_global_text_to_message(original_text, global_additional_text, filter_links)
    
    # 截断以确保不超过1024个字符（Telegram媒体标题限制）
    return truncate_caption(combined_text, 1024)

# ============================================================
# 为纯文本消息准备文本
# ============================================================
def prepare_text_for_message(original_text, global_additional_text, filter_links):
    """为纯文本消息准备文本，确保不超过长度限制"""
    # 首先添加全局文案到原始文本
    combined_text = add_global_text_to_message(original_text, global_additional_text, filter_links)
    
    # 截断以确保不超过4096个字符（Telegram文本消息限制）
    return truncate_caption(combined_text, 4096)

# ============================================================
# 分割过长的标题
# ============================================================
def split_long_caption(combined_text, max_caption_length=1024, max_message_length=4096):
    """
    分割过长的标题：
    1. 如果标题超过1024字符，前1024字符作为媒体标题
    2. 剩余部分作为独立的文本消息发送
    3. 如果剩余部分也很长，继续分割成多条文本消息（每4096字符一条）
    """
    if len(combined_text) <= max_caption_length:
        return combined_text, []  # 标题，后续文本列表
    
    # 分割标题和剩余文本
    caption = combined_text[:max_caption_length]
    remaining_text = combined_text[max_caption_length:]
    
    # 如果剩余文本为空，直接返回
    if not remaining_text.strip():
        return caption, []
    
    # 分割剩余文本为多个消息（每4096字符一条）
    text_messages = []
    while remaining_text:
        if len(remaining_text) <= max_message_length:
            text_messages.append(remaining_text)
            break
        else:
            # 在最后一个空格处分割，避免切分单词
            split_index = remaining_text[:max_message_length].rfind(' ')
            if split_index == -1:
                split_index = max_message_length
            
            text_messages.append(remaining_text[:split_index])
            remaining_text = remaining_text[split_index:].lstrip()
    
    return caption, text_messages
    
# ============================================================
# 兼容性函数：处理不同版本Telethon的answer方法
# ============================================================
async def answer_callback_query(event, text=None):
    """兼容不同版本Telethon的回调查询应答"""
    try:
        if text is None:
            text = "处理中..."
        
        # 尝试使用新版本参数名
        try:
            await event.answer(message=text)
            return True
        except TypeError:
            # 如果失败，尝试使用旧版本参数名
            try:
                await event.answer(text=text)
                return True
            except:
                # 如果还是失败，尝试无参数
                await event.answer()
                return True
    except Exception as e:
        print(f"[WARN] 无法answer回调: {e}")
        return False
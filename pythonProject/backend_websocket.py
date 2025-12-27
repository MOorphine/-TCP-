"""
WebSocket 聊天室后端服务器
基于 FastAPI 和 WebSocket 实现实时聊天功能
支持文本、图片、文件传输，用户认证，消息持久化等
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
import uvicorn
import json
import pymysql
import os
import base64
import uuid
import shutil
from datetime import datetime
from typing import Dict, List
import mimetypes

# 创建 FastAPI 应用实例
app = FastAPI()

# MySQL 数据库配置
MYSQL_CONFIG = {
    "host": "127.0.0.1",  # 数据库主机地址
    "port": 3306,  # 数据库端口
    "user": "root",  # 数据库用户名
    "password": "123456",  # 数据库密码
    "database": "chat_room_db",  # 数据库名称
    "charset": "utf8mb4"  # 字符集，支持 emoji
}

# 文件上传配置
FILE_CONFIG = {
    "upload_dir": "uploads",  # 上传文件根目录
    "image_dir": "uploads/images",  # 图片存储目录
    "file_dir": "uploads/files",  # 文件存储目录
    "max_size": 50 * 1024 * 1024  # 最大文件大小：50MB
}

# 创建上传目录（如果不存在）
os.makedirs(FILE_CONFIG["image_dir"], exist_ok=True)
os.makedirs(FILE_CONFIG["file_dir"], exist_ok=True)

# 将 uploads 目录挂载为静态文件目录，可通过 HTTP 访问
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# 在线用户字典，键为 WebSocket 连接，值为用户信息字典
online_users: Dict[WebSocket, Dict] = {}


def get_mysql_connection():
    """
    获取 MySQL 数据库连接
    Returns:
        pymysql.Connection: 数据库连接对象，失败返回 None
    """
    try:
        return pymysql.connect(**MYSQL_CONFIG)
    except pymysql.Error as e:
        # 实际生产环境应记录日志
        return None


def check_and_init_database():
    """
    检查并初始化数据库表
    如果 users 或 messages 表不存在，则创建它们
    Returns:
        bool: 初始化是否成功
    """
    conn = get_mysql_connection()
    if not conn:
        return False

    cursor = conn.cursor()
    try:
        # 检查 users 表是否存在
        cursor.execute("SHOW TABLES LIKE 'users'")
        users_table_exists = cursor.fetchone()

        # 检查 messages 表是否存在
        cursor.execute("SHOW TABLES LIKE 'messages'")
        messages_table_exists = cursor.fetchone()

        # 如果 users 表不存在，创建它
        if not users_table_exists:
            cursor.execute('''
            CREATE TABLE users (
                id INT PRIMARY KEY AUTO_INCREMENT,
                username VARCHAR(100) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                avatar VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            ''')

        # 如果 messages 表不存在，创建它
        if not messages_table_exists:
            cursor.execute('''
            CREATE TABLE messages (
                id INT PRIMARY KEY AUTO_INCREMENT,
                sender VARCHAR(100) NOT NULL,
                receiver VARCHAR(100) NOT NULL DEFAULT 'public',
                content TEXT NOT NULL,
                msg_type VARCHAR(20) NOT NULL DEFAULT 'text',
                extra TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_sender (sender(50)),
                INDEX idx_receiver (receiver(50)),
                INDEX idx_created (created_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            ''')

        conn.commit()
        return True
    except Exception:
        conn.rollback()
        return False
    finally:
        cursor.close()
        conn.close()


def get_db_cursor():
    """
    获取数据库连接和游标
    Returns:
        tuple: (connection, cursor) 或 (None, None)
    """
    conn = get_mysql_connection()
    if conn:
        # 使用 DictCursor 返回字典格式的结果
        cursor = conn.cursor(pymysql.cursors.DictCursor)
        return conn, cursor
    return None, None


def save_user(username, password, avatar=""):
    """
    保存用户信息到数据库
    如果用户已存在，则更新密码和头像
    Args:
        username (str): 用户名
        password (str): 密码
        avatar (str): 头像 URL
    Returns:
        int or None: 用户 ID 或 None（失败时）
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return None

    try:
        cursor.execute('''
        INSERT INTO users (username, password, avatar) 
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE password = VALUES(password), avatar = VALUES(avatar)
        ''', (username, password, avatar))
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        return None
    finally:
        cursor.close()
        conn.close()


def verify_user(username, password):
    """
    验证用户登录信息
    Args:
        username (str): 用户名
        password (str): 密码
    Returns:
        dict or None: 用户信息字典或 None（验证失败）
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return None

    try:
        cursor.execute('SELECT * FROM users WHERE username = %s AND password = %s',
                       (username, password))
        return cursor.fetchone()
    except Exception:
        return None
    finally:
        cursor.close()
        conn.close()


def save_message(sender, content, msg_type="text", receiver="public", extra_data=None):
    """
    保存消息到数据库
    Args:
        sender (str): 发送者用户名
        content (str): 消息内容
        msg_type (str): 消息类型（text/image/file）
        receiver (str): 接收者，默认为 'public'
        extra_data (dict): 额外数据（如文件信息）
    Returns:
        int or None: 消息 ID 或 None（失败时）
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return None

    extra_json = None

    # 处理图片或文件类型的消息
    if msg_type in ["image", "file"] and extra_data:
        if 'url' in extra_data:
            # 如果已存在 URL，直接使用
            content = extra_data['url']
        elif 'data' in extra_data:
            # 如果是 base64 编码的数据，需要解码保存
            try:
                filename = extra_data.get('filename', f"{uuid.uuid4().hex[:8]}")
                file_ext = extra_data.get('file_ext', '')

                # 根据消息类型选择保存目录
                if msg_type == "image":
                    upload_dir = FILE_CONFIG["image_dir"]
                else:
                    upload_dir = FILE_CONFIG["file_dir"]

                # 生成文件路径
                filepath = os.path.join(upload_dir, filename + file_ext)

                # 解码 base64 数据并保存
                image_data = base64.b64decode(extra_data['data'])
                with open(filepath, 'wb') as f:
                    f.write(image_data)

                # 更新 content 为文件 URL
                content = f"/{filepath}"
                extra_data['url'] = content

                # 删除原始数据以减少存储空间
                if 'data' in extra_data:
                    del extra_data['data']
            except Exception:
                return None

        # 将额外数据转为 JSON 字符串存储
        extra_json = json.dumps(extra_data) if extra_data else None

    try:
        cursor.execute('''
        INSERT INTO messages (sender, receiver, content, msg_type, extra)
        VALUES (%s, %s, %s, %s, %s)
        ''', (sender, receiver, content, msg_type, extra_json))
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        return None
    finally:
        cursor.close()
        conn.close()


def get_public_messages(limit=100, offset=0):
    """
    获取公共聊天消息历史
    Args:
        limit (int): 返回消息数量限制
        offset (int): 偏移量，用于分页
    Returns:
        list: 消息列表
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return []

    try:
        cursor.execute('''
        SELECT id, sender, receiver, content, msg_type, extra, created_at
        FROM messages WHERE receiver = 'public' ORDER BY created_at DESC LIMIT %s OFFSET %s
        ''', (limit, offset))
        messages = cursor.fetchall()

        processed_messages = []
        for msg in messages:
            processed_msg = {
                'id': msg['id'],
                'sender': msg['sender'],
                'receiver': msg['receiver'],
                'content': msg['content'],
                'msg_type': msg['msg_type'],
                'created_at': msg['created_at'].strftime('%H:%M:%S')
                if hasattr(msg['created_at'], 'strftime') else str(msg['created_at'])[:8]
            }

            # 处理 extra 字段
            if msg.get('extra'):
                try:
                    extra_data = json.loads(msg['extra'])
                    # 如果是文件/图片消息，使用 URL 替换 content
                    if msg['msg_type'] in ['image', 'file'] and 'url' in extra_data:
                        processed_msg['content'] = extra_data['url']
                    processed_msg['extra'] = extra_data
                except:
                    processed_msg['extra'] = {}
            else:
                processed_msg['extra'] = {}

            processed_messages.append(processed_msg)

        # 反转列表，使最早的消息在前
        processed_messages.reverse()
        return processed_messages
    except Exception:
        return []
    finally:
        cursor.close()
        conn.close()


def get_private_messages(user1, user2, limit=100, offset=0):
    """
    获取两个用户之间的私聊消息历史
    Args:
        user1 (str): 用户1
        user2 (str): 用户2
        limit (int): 返回消息数量限制
        offset (int): 偏移量
    Returns:
        list: 私聊消息列表
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return []

    try:
        cursor.execute('''
        SELECT * FROM messages 
        WHERE (sender = %s AND receiver = %s) OR (sender = %s AND receiver = %s)
        ORDER BY created_at DESC LIMIT %s OFFSET %s
        ''', (user1, user2, user2, user1, limit, offset))
        messages = cursor.fetchall()

        # 处理每条消息的 extra 字段
        for msg in messages:
            if msg.get('extra'):
                try:
                    extra_data = json.loads(msg['extra'])
                    if msg.get('msg_type') in ['image', 'file'] and 'url' in extra_data:
                        msg['content'] = extra_data['url']
                    msg['extra'] = extra_data
                except:
                    msg['extra'] = {}

        messages.reverse()
        return messages
    except Exception:
        return []
    finally:
        cursor.close()
        conn.close()


def get_recent_contacts(username, limit=20):
    """
    获取用户最近的联系人列表
    Args:
        username (str): 用户名
        limit (int): 返回联系人数量限制
    Returns:
        list: 联系人用户名列表
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return []

    try:
        cursor.execute('''
        SELECT DISTINCT receiver as contact FROM messages WHERE sender = %s AND receiver != 'public' 
        UNION SELECT DISTINCT sender as contact FROM messages WHERE receiver = %s
        ORDER BY (SELECT MAX(created_at) FROM messages m2 
                  WHERE (m2.sender = %s AND m2.receiver = contact) OR (m2.receiver = %s AND m2.sender = contact)) DESC
        LIMIT %s
        ''', (username, username, username, username, limit))
        contacts = cursor.fetchall()
        return [c['contact'] for c in contacts if c['contact'] and c['contact'] != username]
    except Exception:
        return []
    finally:
        cursor.close()
        conn.close()


async def send_to(ws, data):
    """
    向指定 WebSocket 连接发送数据
    Args:
        ws (WebSocket): WebSocket 连接对象
        data (dict): 要发送的数据
    """
    try:
        await ws.send_text(json.dumps(data))
    except:
        # 发送失败，连接可能已关闭
        pass


async def broadcast_users():
    """
    向所有在线用户广播在线用户列表
    """
    # 提取在线用户信息
    users = [{"username": info["username"], "avatar": info.get("avatar", "")}
             for info in online_users.values() if info.get("username")]

    data = {"type": "online_users", "data": users, "count": len(users)}

    # 向所有在线连接发送
    for ws in list(online_users.keys()):
        try:
            await ws.send_text(json.dumps(data))
        except:
            # 发送失败，从在线用户中移除
            if ws in online_users:
                del online_users[ws]


async def broadcast_msg(sender, content, msg_type="text", extra=None):
    """
    向所有在线用户广播公共消息
    Args:
        sender (str): 发送者
        content (str): 消息内容
        msg_type (str): 消息类型
        extra (dict): 额外数据
    """
    data = {
        "type": "public_msg",
        "msg_type": msg_type,
        "sender": sender,
        "content": content,
        "time": datetime.now().strftime("%H:%M:%S"),
        **(extra or {})
    }

    # 保存到数据库
    save_message(sender, content, msg_type, "public", extra)

    # 广播给所有在线用户
    for ws in list(online_users.keys()):
        await send_to(ws, data)


async def send_private(sender, receiver, content, msg_type="text", extra=None):
    """
    发送私聊消息
    Args:
        sender (str): 发送者
        receiver (str): 接收者
        content (str): 消息内容
        msg_type (str): 消息类型
        extra (dict): 额外数据
    Returns:
        bool: 发送是否成功（接收者在线时成功）
    """
    extra = extra or {}

    # 查找接收者的 WebSocket 连接
    receiver_ws = next((ws for ws, info in online_users.items()
                        if info.get("username") == receiver), None)

    # 保存消息到数据库
    save_message(sender, content, msg_type, receiver, extra)

    # 如果接收者不在线，返回失败
    if not receiver_ws:
        return False

    # 构建消息数据
    msg_data = {
        "type": "private_msg",
        "msg_type": msg_type,
        "sender": sender,
        "receiver": receiver,
        "content": content,
        "time": datetime.now().strftime("%H:%M:%S"),
        **extra
    }

    # 发送给接收者
    await send_to(receiver_ws, msg_data)

    # 同时发送给发送者（标记为自己发送）
    sender_ws = next((ws for ws, info in online_users.items()
                      if info.get("username") == sender), None)
    if sender_ws:
        await send_to(sender_ws, {**msg_data, "is_self": True})

    return True


@app.websocket("/ws/chat")
async def ws_handler(websocket: WebSocket):
    """
    WebSocket 连接处理函数
    Args:
        websocket (WebSocket): WebSocket 连接对象
    """
    current_user = {"username": "", "avatar": ""}

    try:
        # 接受 WebSocket 连接
        await websocket.accept()

        # 持续处理消息
        while True:
            # 接收消息
            data = await websocket.receive_text()
            req = json.loads(data)
            cmd = req.get("type", "")

            # 1. 登录命令
            if cmd == "login":
                username = req.get("username", "").strip()
                password = req.get("password", "").strip()
                avatar = req.get("avatar", "")

                # 验证用户
                user = verify_user(username, password)
                if not user:
                    # 用户不存在，注册新用户
                    save_user(username, password, avatar)
                    user = {"username": username, "avatar": avatar}

                # 更新当前用户信息
                current_user = {"username": username, "avatar": avatar}
                online_users[websocket] = current_user

                # 发送登录成功响应
                await send_to(websocket, {
                    "type": "login_response",
                    "status": "success",
                    "msg": "登录成功",
                    "username": username,
                    "avatar": avatar
                })

                # 广播在线用户列表更新
                await broadcast_users()

                # 发送欢迎消息
                welcome_msg = f"欢迎 {username} 加入聊天室！"
                await send_to(websocket, {
                    "type": "public_msg",
                    "sender": "系统",
                    "content": welcome_msg,
                    "time": datetime.now().strftime("%H:%M:%S")
                })

                # 发送公共聊天历史
                public_history = get_public_messages(50, 0)
                if public_history:
                    await send_to(websocket, {
                        "type": "history_public",
                        "history": public_history
                    })

                # 发送最近联系人
                contacts = get_recent_contacts(username, 10)
                if contacts:
                    await send_to(websocket, {
                        "type": "recent_contacts",
                        "contacts": contacts
                    })

            # 2. 发送公共消息命令
            elif cmd == "send_public":
                if not current_user["username"]:
                    await send_to(websocket, {"type": "error", "msg": "请先登录"})
                    continue

                content = req.get("content", "").strip()
                msg_type = req.get("msg_type", "text")
                extra = req.get("extra", {})

                if not content and msg_type == "text":
                    await send_to(websocket, {"type": "error", "msg": "消息不能为空"})
                    continue

                await broadcast_msg(current_user["username"], content, msg_type, extra)

            # 3. 发送私聊消息命令
            elif cmd == "send_private":
                if not current_user["username"]:
                    await send_to(websocket, {"type": "error", "msg": "请先登录"})
                    continue

                receiver = req.get("receiver", "").strip()
                content = req.get("content", "").strip()
                msg_type = req.get("msg_type", "text")
                extra = req.get("extra", {})

                if not receiver:
                    await send_to(websocket, {"type": "error", "msg": "请指定接收者"})
                    continue

                if not content and msg_type == "text":
                    await send_to(websocket, {"type": "error", "msg": "消息不能为空"})
                    continue

                if receiver == current_user["username"]:
                    await send_to(websocket, {"type": "error", "msg": "不能给自己发送私聊消息"})
                    continue

                # 发送私聊消息
                success = await send_private(current_user["username"], receiver, content, msg_type, extra)
                if not success:
                    await send_to(websocket, {
                        "type": "warning",
                        "msg": f"用户 {receiver} 不在线，消息已保存"
                    })

            # 4. 获取历史消息命令
            elif cmd == "get_history":
                if not current_user["username"]:
                    await send_to(websocket, {"type": "error", "msg": "请先登录"})
                    continue

                target = req.get("target_user", "").strip()
                limit = req.get("limit", 100)
                offset = req.get("offset", 0)

                if not target:
                    # 获取公共历史
                    history = get_public_messages(limit, offset)
                    await send_to(websocket, {
                        "type": "history_public",
                        "history": history,
                        "limit": limit,
                        "offset": offset
                    })
                else:
                    # 获取私聊历史
                    history = get_private_messages(current_user["username"], target, limit, offset)
                    await send_to(websocket, {
                        "type": "history_private",
                        "target_user": target,
                        "history": history,
                        "limit": limit,
                        "offset": offset
                    })

            # 5. 获取在线用户列表命令
            elif cmd == "get_users":
                users = [{"username": info["username"], "avatar": info.get("avatar", "")}
                         for info in online_users.values() if info.get("username")]
                await send_to(websocket, {
                    "type": "online_users",
                    "data": users,
                    "count": len(users)
                })

            # 6. 断开连接命令
            elif cmd == "disconnect":
                if websocket in online_users:
                    user = online_users[websocket].get("username", "")
                    del online_users[websocket]
                    await broadcast_users()
                    await broadcast_msg("系统", f"{user} 离开了聊天室")
                break

    except WebSocketDisconnect:
        # WebSocket 连接断开
        if websocket in online_users:
            user = online_users[websocket].get("username", "")
            del online_users[websocket]
            await broadcast_users()
            await broadcast_msg("系统", f"{user} 离开了聊天室")


def save_uploaded_file(file, file_type="image"):
    """
    保存上传的文件
    Args:
        file (UploadFile): FastAPI 上传文件对象
        file_type (str): 文件类型（image/file）
    Returns:
        tuple: (url, 保存的文件名, 原始文件名) 或 (None, None, None)
    """
    try:
        # 获取文件扩展名
        file_ext = os.path.splitext(file.filename)[1].lower()
        if not file_ext:
            file_ext = ".jpg" if file_type == "image" else ".bin"

        # 生成唯一文件名
        filename = f"{uuid.uuid4().hex}{file_ext}"

        # 选择保存目录
        if file_type == "image":
            upload_dir = FILE_CONFIG["image_dir"]
        else:
            upload_dir = FILE_CONFIG["file_dir"]

        # 保存文件
        filepath = os.path.join(upload_dir, filename)
        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        return f"/{filepath}", filename, file.filename
    except Exception:
        return None, None, None


@app.post("/api/upload_image")
async def upload_image(file: UploadFile = File(...), username: str = Form(...),
                       chat_mode: str = Form("public"), target_user: str = Form(None)):
    """
    HTTP API: 上传图片
    Args:
        file (UploadFile): 上传的图片文件
        username (str): 上传者用户名
        chat_mode (str): 聊天模式（public/private）
        target_user (str): 私聊目标用户
    Returns:
        dict: 上传结果
    """
    # 允许的图片格式
    allowed_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']
    file_ext = os.path.splitext(file.filename)[1].lower()

    if file_ext not in allowed_extensions:
        return {"status": "error", "message": f"不支持的文件格式: {file_ext}"}

    # 检查文件大小
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size > FILE_CONFIG["max_size"]:
        return {"status": "error", "message": "图片太大，请上传小于50MB的图片"}

    # 保存文件
    url, filename, original_filename = save_uploaded_file(file, "image")
    if not url:
        return {"status": "error", "message": "上传失败"}

    return {
        "status": "success",
        "url": url,
        "filename": original_filename,
        "size": file_size
    }


@app.post("/api/upload_file")
async def upload_file(file: UploadFile = File(...), username: str = Form(...),
                      chat_mode: str = Form("public"), target_user: str = Form(None)):
    """
    HTTP API: 上传普通文件
    Args:
        file (UploadFile): 上传的文件
        username (str): 上传者用户名
        chat_mode (str): 聊天模式
        target_user (str): 私聊目标用户
    Returns:
        dict: 上传结果
    """
    # 检查文件大小
    file.file.seek(0, 2)
    file_size = file.file.tell()
    file.file.seek(0)

    if file_size > FILE_CONFIG["max_size"]:
        return {"status": "error", "message": "文件太大，请上传小于50MB的文件"}

    # 保存文件
    url, filename, original_filename = save_uploaded_file(file, "file")
    if not url:
        return {"status": "error", "message": "上传失败"}

    return {
        "status": "success",
        "url": url,
        "filename": original_filename,
        "size": file_size
    }


@app.get("/api/stats")
async def get_stats():
    """
    HTTP API: 获取系统统计信息
    Returns:
        dict: 统计信息
    """
    conn, cursor = get_db_cursor()
    if not conn or not cursor:
        return {"error": "数据库连接失败"}

    try:
        # 统计总消息数
        cursor.execute('SELECT COUNT(*) as total FROM messages')
        total_msgs = cursor.fetchone()['total']

        # 统计总用户数
        cursor.execute('SELECT COUNT(*) as total FROM users')
        total_users = cursor.fetchone()['total']

        # 统计公共消息数
        cursor.execute("SELECT COUNT(*) as total FROM messages WHERE receiver = 'public'")
        public_msgs = cursor.fetchone()['total']

        # 统计私聊消息数
        cursor.execute("SELECT COUNT(*) as total FROM messages WHERE receiver != 'public'")
        private_msgs = cursor.fetchone()['total']

        return {
            "total_messages": total_msgs,
            "total_users": total_users,
            "public_messages": public_msgs,
            "private_messages": private_msgs,
            "online_users": len(online_users)
        }
    except Exception as e:
        return {"error": f"查询失败: {e}"}
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    """
    主程序入口
    """
    # 初始化数据库
    if check_and_init_database():
        print("数据库初始化完成")

    # 打印服务信息
    print(f"WebSocket: ws://127.0.0.1:8000/ws/chat")
    print(f"HTTP API: http://127.0.0.1:8000/api/stats")
    print(f"图片上传: http://127.0.0.1:8000/api/upload_image")
    print(f"文件上传: http://127.0.0.1:8000/api/upload_file")

    # 启动服务器
    uvicorn.run(app, host="0.0.0.0", port=8000)
































































































































































































































































































































































































    
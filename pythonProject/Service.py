# -*- coding: utf-8 -*-
# 导入必要的库：网络通信、多线程、时间处理、数据库操作和日期时间处理
import socket
import threading
import time
import pymysql
from datetime import datetime

# ==================== MySQL 配置项 ====================
# 数据库连接配置字典，包含连接所需的所有参数
MYSQL_CONFIG = {
    "host": "127.0.0.1",  # 数据库主机地址（本地回环地址）
    "port": 3306,  # 数据库端口（MySQL默认端口）
    "user": "root",  # 数据库登录用户名
    "password": "123456",  # 数据库登录密码（实际使用需修改）
    "database": "chat_room_db",  # 要连接的数据库名称
    "charset": "utf8mb4",  # 字符集（支持emoji等特殊字符）
    "init_command": "SET NAMES utf8mb4",  # 初始化命令，确保编码正确
    "use_unicode": True  # 使用Unicode编码处理字符串
}


# ==================== MySQL 操作工具函数 ====================
def get_mysql_connection():
    """
    创建并返回MySQL数据库连接对象

    功能：
    - 使用全局配置的MYSQL_CONFIG创建数据库连接
    - 捕获连接过程中的异常并打印错误信息

    返回：
    - 成功：pymysql连接对象
    - 失败：None
    """
    try:
        # 使用解包方式传入配置参数创建连接
        conn = pymysql.connect(**MYSQL_CONFIG)
        return conn
    except pymysql.Error as e:
        print(f"【数据库异常】创建MySQL连接失败：{e}")
        return None


def check_database_tables():
    """
    检查必要的数据库表是否存在（user表和tcp_message_log表）

    功能：
    - 验证系统运行所需的核心表结构是否存在
    - 为服务启动提供前置检查，避免运行中出现表不存在的错误

    返回：
    - 元组 (检查结果, 消息说明)
      - 成功：(True, "数据库检查通过")
      - 失败：(False, 错误信息/缺失表列表)
    """
    conn = None
    cursor = None
    try:
        # 获取数据库连接
        conn = get_mysql_connection()
        if not conn:
            return False, "无法连接数据库"

        # 创建游标对象执行SQL
        cursor = conn.cursor()

        # 检查user表是否存在（用户认证用）
        cursor.execute("SHOW TABLES LIKE 'user'")
        user_table_exists = cursor.fetchone()  # 存在返回表名，否则返回None

        # 检查tcp_message_log表是否存在（消息日志用）
        cursor.execute("SHOW TABLES LIKE 'tcp_message_log'")
        log_table_exists = cursor.fetchone()

        # 收集缺失的表
        missing_tables = []
        if not user_table_exists:
            missing_tables.append("user")
        if not log_table_exists:
            missing_tables.append("tcp_message_log")

        # 根据检查结果返回对应信息
        if missing_tables:
            return False, f"缺少必要的数据库表：{', '.join(missing_tables)}"

        return True, "数据库检查通过"

    except Exception as e:
        return False, f"数据库检查异常：{str(e)}"
    finally:
        # 确保资源释放：先关闭游标，再关闭连接
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def verify_user(username, password):
    """
    验证用户名和密码（明文对比）

    功能：
    - 从数据库查询指定用户名的用户信息
    - 验证密码是否匹配（明文对比，仅用于测试环境）

    参数：
    - username: 待验证的用户名
    - password: 待验证的密码（明文）

    返回：
    - 元组 (验证结果, 附加信息)
      - 成功：(True, 用户昵称)
      - 失败：(False, 错误信息)
    """
    conn = None
    cursor = None
    try:
        # 获取数据库连接
        conn = get_mysql_connection()
        if not conn:
            return (False, "数据库连接失败")

        cursor = conn.cursor()
        # 查询用户信息（仅查询状态为1的启用用户）
        query_sql = "SELECT user_id, nickname, password FROM `user` WHERE username = %s AND status = 1"
        cursor.execute(query_sql, (username,))  # 使用参数化查询防止SQL注入
        user_info = cursor.fetchone()  # 获取查询结果

        # 检查用户是否存在
        if not user_info:
            return (False, "用户名不存在或账号已禁用")

        # 解析查询结果
        user_id, nickname, db_plain_password = user_info
        # 安全处理昵称（确保不为空）
        nickname = str(nickname) if nickname else "未知用户"
        # 直接对比明文密码（注意：生产环境必须使用加密存储和验证）
        if password == db_plain_password:
            return (True, nickname)
        else:
            return (False, "密码错误")
    except pymysql.Error as e:
        error_msg = str(e)
        print(f"【数据库异常】查询用户失败：{error_msg}")
        return (False, f"数据库查询异常：{error_msg}")
    finally:
        # 确保资源释放
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def insert_message_log(client_ip, client_port, send_msg, response_msg):
    """
    插入客户端消息日志到MySQL数据库

    功能：
    - 记录客户端与服务端的交互信息
    - 包括客户端IP、端口、发送的消息、服务端响应等

    参数：
    - client_ip: 客户端IP地址
    - client_port: 客户端端口号
    - send_msg: 客户端发送的消息
    - response_msg: 服务端返回的响应

    返回：
    - 布尔值：True表示插入成功，False表示失败
    """
    conn = None
    cursor = None
    try:
        # 获取数据库连接
        conn = get_mysql_connection()
        if not conn:
            print(f"【数据库警告】无法连接数据库，跳过日志记录")
            return False

        cursor = conn.cursor()

        # 先检查表是否存在
        cursor.execute("SHOW TABLES LIKE 'tcp_message_log'")
        table_exists = cursor.fetchone()

        if not table_exists:
            print(f"【数据库警告】tcp_message_log 表不存在，跳过日志记录")
            return False

        # 插入日志的SQL语句
        insert_sql = """
        INSERT INTO tcp_message_log (client_ip, client_port, send_msg, response_msg)
        VALUES (%s, %s, %s, %s)
        """

        # 安全处理消息内容（确保为字符串且编码正确）
        try:
            send_msg_str = str(send_msg) if send_msg else ''
            response_msg_str = str(response_msg) if response_msg else ''

            # 确保是utf-8编码（处理可能的字节类型）
            if isinstance(send_msg_str, bytes):
                send_msg_str = send_msg_str.decode('utf-8', errors='replace')  # 错误替换避免崩溃
            if isinstance(response_msg_str, bytes):
                response_msg_str = response_msg_str.decode('utf-8', errors='replace')

            # 执行插入并提交事务
            cursor.execute(insert_sql, (client_ip, client_port, send_msg_str, response_msg_str))
            conn.commit()
            print(f"【数据库操作】消息日志插入成功，客户端：{client_ip}:{client_port}")
            return True
        except Exception as e:
            # 发生错误时回滚事务
            conn.rollback()
            print(f"【数据库异常】处理消息内容失败：{e}，客户端：{client_ip}:{client_port}")
            return False

    except pymysql.Error as e:
        if conn:
            conn.rollback()  # 数据库错误时回滚
        error_msg = str(e)
        print(f"【数据库异常】插入消息日志失败：{error_msg}，客户端：{client_ip}:{client_port}")
        return False
    except Exception as e:
        print(f"【未知异常】插入消息日志失败：{e}，客户端：{client_ip}:{client_port}")
        return False
    finally:
        # 确保资源释放
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def query_latest_message():
    """
    查询数据库中最新的一条消息记录

    功能：
    - 获取最近一次客户端与服务端的交互日志
    - 用于向当前客户端展示最新系统消息

    返回：
    - 字符串：格式化的查询结果或错误信息
    """
    conn = None
    cursor = None
    try:
        # 获取数据库连接
        conn = get_mysql_connection()
        if not conn:
            return "【查询失败】无法连接MySQL数据库"

        cursor = conn.cursor()

        # 先检查表是否存在
        cursor.execute("SHOW TABLES LIKE 'tcp_message_log'")
        table_exists = cursor.fetchone()

        if not table_exists:
            return "【查询结果】消息日志表尚未创建，请先创建数据库表"

        # 关闭普通游标，使用字典游标（方便按字段名访问结果）
        cursor.close()
        cursor = conn.cursor(pymysql.cursors.DictCursor)

        # 查询最新的一条消息记录（按ID倒序取第一条）
        query_sql = """
        SELECT client_ip, client_port, send_msg, send_time, response_msg
        FROM tcp_message_log
        ORDER BY id DESC
        LIMIT 1
        """
        cursor.execute(query_sql)
        result = cursor.fetchone()  # 获取单条结果

        # 处理无记录的情况
        if not result:
            return "【查询结果】数据库中暂无消息日志"

        # 格式化时间字段
        send_time = result.get('send_time')
        send_time_str = send_time.strftime('%Y-%m-%d %H:%M:%S') if send_time else '未知时间'

        # 安全转换字段值（确保为字符串）
        client_ip = str(result.get('client_ip', '未知IP'))
        client_port = str(result.get('client_port', '未知端口'))

        # 处理消息内容（确保编码正确）
        send_msg = result.get('send_msg', '无消息内容')
        response_msg = result.get('response_msg', '无响应内容')

        # 处理可能的字节类型数据
        if isinstance(send_msg, bytes):
            send_msg = send_msg.decode('utf-8', errors='replace')
        if isinstance(response_msg, bytes):
            response_msg = response_msg.decode('utf-8', errors='replace')

        # 最终确保字符串类型（处理None的情况）
        send_msg = str(send_msg) if send_msg is not None else '无消息内容'
        response_msg = str(response_msg) if response_msg is not None else '无响应内容'

        # 构建格式化的返回结果
        formatted_result = (
            f"最新消息日志：\n"
            f"  客户端地址：{client_ip}:{client_port}\n"
            f"  客户端消息：{send_msg}\n"
            f"  接收时间：{send_time_str}\n"
            f"  服务端响应：{response_msg}"
        )
        return formatted_result

    except pymysql.Error as e:
        error_msg = str(e)
        print(f"【数据库异常】查询最新消息失败：{error_msg}")

        # 特别处理表不存在的错误（兼容不同语言的错误提示）
        if "1146" in error_msg or "doesn't exist" in error_msg or "不存在" in error_msg:
            return "【查询失败】消息日志表不存在，请先创建数据库表"

        return f"【查询失败】数据库操作异常：{error_msg}"
    except Exception as e:
        error_msg = str(e)
        print(f"【未知异常】查询最新消息失败：{error_msg}")
        return f"【查询失败】系统异常：{error_msg}"
    finally:
        # 确保资源释放
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# ==================== 客户端处理函数 ====================
def safe_send(conn, message):
    """
    安全发送消息，确保UTF-8编码

    功能：
    - 处理消息编码转换
    - 捕获发送过程中的异常
    - 确保消息能正确发送到客户端

    参数：
    - conn: 客户端连接对象
    - message: 要发送的消息（字符串或字节）

    返回：
    - 布尔值：True表示发送成功，False表示失败
    """
    try:
        if isinstance(message, str):
            # 将字符串编码为UTF-8字节流（错误替换模式避免崩溃）
            message = message.encode('utf-8', errors='replace')
        conn.send(message)  # 发送数据
        return True
    except Exception as e:
        print(f"【发送失败】安全发送消息异常：{e}")
        return False


def safe_recv(conn, buffer_size=1024):
    """
    安全接收消息

    功能：
    - 接收客户端发送的消息并解码
    - 处理接收过程中的异常
    - 确保中文等特殊字符能正确解析

    参数：
    - conn: 客户端连接对象
    - buffer_size: 接收缓冲区大小，默认1024字节

    返回：
    - 成功：解码后的字符串（去除首尾空白）
    - 失败/断开：None
    """
    try:
        data = conn.recv(buffer_size)  # 接收数据
        if data:
            # 解码为UTF-8字符串（错误替换模式避免崩溃）
            return data.decode('utf-8', errors='replace').strip()
        return None  # 数据为空表示连接断开
    except Exception as e:
        print(f"【接收失败】安全接收消息异常：{e}")
        return None


def handle_client(conn, client_addr):
    """
    处理单个客户端连接：登录验证 -> 消息交互 -> 连接关闭

    工作流程：
    1. 接收客户端连接后，引导用户输入用户名和密码
    2. 验证通过后进入消息交互模式
    3. 接收客户端消息并返回响应，同时记录交互日志
    4. 客户端发送quit/exit或断开连接时，结束交互并释放资源

    参数：
    - conn: 客户端连接对象（socket）
    - client_addr: 客户端地址元组 (IP, 端口)
    """
    client_ip, client_port = client_addr  # 解析客户端地址
    print(f"【新连接】客户端 {client_ip}:{client_port} 已建立连接，开始登录验证流程...")
    is_login_success = False  # 登录状态标记
    user_nickname = ""  # 登录用户昵称

    # 设置登录流程超时（30秒内未完成登录则断开）
    conn.settimeout(30)

    try:
        # ---------------------- 第一步：接收用户名 ----------------------
        login_prompt_username = "【登录请求】请输入你的用户名："
        if not safe_send(conn, login_prompt_username):
            print(f"【登录异常】向 {client_ip}:{client_port} 发送用户名提示失败")
            return
        print(f"【登录流程】向 {client_ip}:{client_port} 发送用户名输入提示")

        # 接收用户名
        username_data = safe_recv(conn)
        if not username_data:
            print(f"【登录异常】客户端 {client_ip}:{client_port} 未发送用户名")
            safe_send(conn, "【登录异常】未收到用户名，连接即将关闭")
            time.sleep(1)  # 等待消息发送完成
            return
        username = username_data
        print(f"【登录流程】收到 {client_ip}:{client_port} 用户名：{username}")

        # ---------------------- 第二步：接收密码 ----------------------
        login_prompt_password = "【登录请求】请输入你的密码："
        if not safe_send(conn, login_prompt_password):
            print(f"【登录异常】向 {client_ip}:{client_port} 发送密码提示失败")
            return
        print(f"【登录流程】向 {client_ip}:{client_port} 发送密码输入提示")

        # 接收密码
        password_data = safe_recv(conn)
        if not password_data:
            print(f"【登录异常】客户端 {client_ip}:{client_port} 未发送密码")
            safe_send(conn, "【登录异常】未收到密码，连接即将关闭")
            time.sleep(1)
            return
        password = password_data
        print(f"【登录流程】收到 {client_ip}:{client_port} 密码：{password}（明文显示）")

        # ---------------------- 第三步：验证账号密码 ----------------------
        verify_result, verify_msg = verify_user(username, password)
        if verify_result:
            # 登录成功处理
            is_login_success = True
            user_nickname = verify_msg
            login_success_msg = f"【登录成功】欢迎你，{user_nickname}！已进入聊天室，可开始发送消息（输入quit/exit退出）"
            safe_send(conn, login_success_msg)
            print(f"【登录成功】客户端 {client_ip}:{client_port}（{username}/{user_nickname}）验证通过")
        else:
            # 登录失败处理
            login_fail_msg = f"【登录失败】{verify_msg}，连接即将中断"
            safe_send(conn, login_fail_msg)
            print(f"【登录失败】客户端 {client_ip}:{client_port}（{username}）验证失败：{verify_msg}")
            time.sleep(1)
            return

        # ---------------------- 第四步：正常消息交互 ----------------------
        conn.settimeout(None)  # 取消超时限制，进入持续通信模式
        print(f"【通信流程】客户端 {client_ip}:{client_port}（{user_nickname}）进入正常通信模式")

        # 消息循环：持续接收并处理客户端消息
        while True:
            recv_data = safe_recv(conn)
            if not recv_data:
                print(f"【连接断开】客户端 {client_ip}:{client_port}（{user_nickname}）主动下线")
                break

            # 检查退出命令
            if recv_data.lower() in ['quit', 'exit']:
                print(f"【连接断开】客户端 {client_ip}:{client_port}（{user_nickname}）主动退出")
                safe_send(conn, "【退出成功】已断开与服务端的连接")
                time.sleep(0.5)  # 等待退出消息发送完成
                break

            # 处理正常消息
            client_msg = recv_data
            print(f"【收到消息】来自 {client_ip}:{client_port}（{user_nickname}）：{client_msg}")

            # 构造服务端响应内容
            db_query_result = query_latest_message()  # 查询最新消息日志
            current_time = time.strftime('%Y-%m-%d %H:%M:%S')  # 当前时间
            server_response = (
                f"服务端已接收你的消息：{client_msg}\n"
                f"服务端接收时间：{current_time}\n"
                f"当前登录用户：{user_nickname}\n"
                f"--- 数据库查询结果 ---\n"
                f"{db_query_result}"
            )

            # 发送响应并记录日志
            safe_send(conn, server_response)
            print(f"【发送响应】向 {client_ip}:{client_port}（{user_nickname}）发送完成")
            insert_message_log(client_ip, client_port, client_msg, server_response)

    except socket.timeout:
        # 登录超时处理
        print(f"【登录超时】客户端 {client_ip}:{client_port} 30秒内未完成登录交互")
        safe_send(conn, "【登录超时】超过30秒未操作，连接即将关闭")
        time.sleep(1)
    except Exception as e:
        # 其他异常处理
        error_msg = str(e)
        print(f"【客户端处理异常】{error_msg}")

        try:
            # 向客户端发送简化的错误信息（避免敏感信息泄露）
            safe_error_msg = f"【服务端异常】{error_msg[:100]}..." if len(error_msg) > 100 else f"【服务端异常】{error_msg}"
            safe_send(conn, safe_error_msg + "，连接即将关闭")
            time.sleep(1)
        except:
            pass  # 发送失败时不做处理
    finally:
        # 确保连接关闭（无论正常结束还是异常）
        try:
            conn.close()
        except:
            pass  # 关闭失败时不做处理

        # 计算当前在线人数（主线程+客户端线程）
        # 登录成功的线程数计算：总活跃线程 - 主线程 - 自身线程
        # 未登录的线程数计算：总活跃线程 - 主线程
        online_count = threading.active_count() - 2 if is_login_success else threading.active_count() - 1
        status = f"（{user_nickname}）" if is_login_success else ""
        print(f"【连接关闭】客户端 {client_ip}:{client_port}{status} 连接已优雅释放，当前在线数：{online_count}")


# ==================== 服务端核心逻辑 ====================
def tcp_server_keep_alive_with_mysql_and_login():
    """
    带MySQL日志和登录验证的TCP服务端主函数

    功能：
    1. 启动前检查数据库表结构完整性
    2. 提供友好的错误提示和修复建议
    3. 创建TCP服务器并监听指定端口
    4. 使用多线程处理多个客户端连接
    5. 支持优雅关闭服务
    """
    # 服务启动前的数据库检查
    print("=" * 60)
    print("【数据库检查】正在检查数据库表结构...")
    db_ok, db_msg = check_database_tables()

    # 处理数据库检查失败的情况
    if not db_ok:
        print(f"【数据库警告】{db_msg}")
        print("\n" + "=" * 60)
        print("【SQL修复建议】请执行以下SQL创建缺失的表：")
        print("=" * 60)
        # 提供创建tcp_message_log表的SQL语句（user表结构未提供，需根据实际情况创建）
        print("""
-- 如果缺少 tcp_message_log 表，执行以下SQL：
CREATE TABLE IF NOT EXISTS `tcp_message_log` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `client_ip` VARCHAR(45) NOT NULL,
    `client_port` INT NOT NULL,
    `send_msg` TEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
    `response_msg` TEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
    `send_time` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        print("=" * 60)

        # 询问用户是否继续启动服务
        choice = input("\n是否继续启动服务？(y/n): ").strip().lower()
        if choice != 'y':
            print("【服务终止】由于数据库不完整，服务端停止启动")
            return

    print(f"【数据库状态】{db_msg}")
    print("=" * 60 + "\n")

    # 创建TCP服务器套接字
    # socket.AF_INET: 使用IPv4地址族
    # socket.SOCK_STREAM: 使用TCP协议
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # 设置端口复用（避免服务重启时出现地址已被占用的错误）
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_address = ('', 9999)  # 绑定所有可用网络接口的9999端口
    server_socket.bind(server_address)
    server_socket.listen(5)  # 最大监听队列长度为5

    # 打印服务启动信息
    print(f"【服务启动】TCP服务端已运行（明文密码验证+MySQL+中文支持），监听地址：{server_address}")
    print(f"【MySQL配置】{MYSQL_CONFIG['host']}:{MYSQL_CONFIG['port']}/{MYSQL_CONFIG['database']}")
    print(f"【注意】当前使用明文密码验证，仅适用于测试场景，生产环境禁止使用！")
    print(f"【提示】按下 Ctrl+C 可停止服务端\n")

    try:
        # 主循环：持续接收客户端连接
        while True:
            # 接受客户端连接（阻塞操作）
            conn, client_addr = server_socket.accept()
            # 创建新线程处理客户端（守护线程，主程序退出时自动结束）
            client_thread = threading.Thread(
                target=handle_client,
                args=(conn, client_addr),
                daemon=True
            )
            client_thread.start()  # 启动线程
    except KeyboardInterrupt:
        # 处理用户主动中断（Ctrl+C）
        print(f"\n【服务停止】用户主动终止服务端")
    except Exception as e:
        # 处理服务运行中的异常
        print(f"\n【服务异常】服务端运行异常：{e}")
    finally:
        # 确保服务器套接字关闭
        server_socket.close()
        print(f"【资源释放】服务端套接字已关闭，端口 {server_address[1]} 已释放")


# 程序入口：当直接运行该脚本时启动服务
if __name__ == "__main__":
    tcp_server_keep_alive_with_mysql_and_login()
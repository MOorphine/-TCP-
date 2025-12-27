# -*- coding: utf-8 -*-
import pymysql
import getpass
import sys


def create_database():
    """
    创建聊天室数据库和表结构
    """
    print("=" * 60)
    print("【聊天室数据库初始化工具】")
    print("=" * 60)

    # 获取数据库连接信息
    print("\n请输入MySQL数据库连接信息：")
    host = input("主机地址 [默认: 127.0.0.1]: ").strip() or "127.0.0.1"
    port = input("端口号 [默认: 3306]: ").strip() or "3306"
    user = input("用户名 [默认: root]: ").strip() or "root"
    password = getpass.getpass("密码: ")

    # 数据库名称
    database_name = "chat_room_db"

    # 连接MySQL服务器（不指定数据库）
    try:
        print(f"\n正在连接MySQL服务器 {host}:{port}...")
        conn = pymysql.connect(
            host=host,
            port=int(port),
            user=user,
            password=password,
            charset='utf8mb4'
        )
        cursor = conn.cursor()
        print("✓ MySQL服务器连接成功")
    except Exception as e:
        print(f"✗ 连接MySQL服务器失败: {e}")
        sys.exit(1)

    try:
        # 1. 创建数据库（如果不存在）
        print(f"\n1. 创建数据库 '{database_name}'...")
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS {database_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.commit()
        print(f"   ✓ 数据库 '{database_name}' 创建/检查完成")

        # 切换到新数据库
        cursor.execute(f"USE {database_name}")

        # 2. 创建 user 表
        print("\n2. 创建 user 表...")
        create_user_table_sql = """
        CREATE TABLE IF NOT EXISTS `user` (
            `user_id` INT NOT NULL AUTO_INCREMENT,
            `username` VARCHAR(50) NOT NULL,
            `password` VARCHAR(100) NOT NULL,
            `nickname` VARCHAR(100) DEFAULT NULL,
            `status` TINYINT DEFAULT 1 COMMENT '0=禁用, 1=启用',
            `create_time` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            `update_time` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            PRIMARY KEY (`user_id`),
            UNIQUE KEY `uk_username` (`username`),
            KEY `idx_status` (`status`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
        cursor.execute(create_user_table_sql)
        print("   ✓ user 表创建/检查完成")

        # 3. 创建 tcp_message_log 表
        print("\n3. 创建 tcp_message_log 表...")
        create_log_table_sql = """
        CREATE TABLE IF NOT EXISTS `tcp_message_log` (
            `id` INT NOT NULL AUTO_INCREMENT,
            `client_ip` VARCHAR(45) NOT NULL,
            `client_port` INT NOT NULL,
            `send_msg` TEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
            `response_msg` TEXT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci,
            `send_time` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (`id`),
            KEY `idx_client_ip` (`client_ip`),
            KEY `idx_send_time` (`send_time`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """
        cursor.execute(create_log_table_sql)
        print("   ✓ tcp_message_log 表创建/检查完成")

        conn.commit()
        print("\n" + "=" * 60)
        print("【数据库初始化完成】")
        print(f"   数据库: {database_name}")
        print(f"   表结构: user, tcp_message_log")
        print("=" * 60)

        # 询问是否插入测试数据
        insert_test_data = input("\n是否插入测试用户数据？(y/n): ").strip().lower()
        if insert_test_data == 'y':
            insert_test_users(cursor, conn)

    except Exception as e:
        print(f"✗ 数据库初始化失败: {e}")
        conn.rollback()
    finally:
        cursor.close()
        conn.close()
        print("\n数据库连接已关闭")


def insert_test_users(cursor, conn):
    """
    插入测试用户数据
    """
    print("\n正在插入测试用户数据...")

    test_users = [
        # username, password, nickname, status
        ("admin", "admin123", "管理员", 1),
        ("user1", "user123", "用户一号", 1),
        ("user2", "user123", "用户二号", 1),
        ("test", "test123", "测试用户", 1),
        ("guest", "guest123", "访客用户", 0),  # 禁用状态
    ]

    try:
        # 清空现有数据（可选）
        clear_data = input("是否清空现有用户数据？(y/n): ").strip().lower()
        if clear_data == 'y':
            cursor.execute("TRUNCATE TABLE `user`")
            print("   ✓ 已清空现有用户数据")

        # 插入测试用户
        for username, password, nickname, status in test_users:
            # 检查用户是否已存在
            cursor.execute("SELECT user_id FROM `user` WHERE username = %s", (username,))
            if cursor.fetchone():
                print(f"   跳过 '{username}'，用户已存在")
                continue

            insert_sql = """
            INSERT INTO `user` (username, password, nickname, status)
            VALUES (%s, %s, %s, %s)
            """
            cursor.execute(insert_sql, (username, password, nickname, status))
            print(f"   ✓ 插入用户: {username} ({nickname})")

        conn.commit()
        print(f"\n✓ 成功插入 {len(test_users)} 个测试用户")

        # 显示插入的用户列表
        print("\n【测试用户列表】")
        print("-" * 50)
        print(f"{'用户名':<10} {'密码':<10} {'昵称':<10} {'状态':<6}")
        print("-" * 50)
        for username, password, nickname, status in test_users:
            status_text = "启用" if status == 1 else "禁用"
            print(f"{username:<10} {password:<10} {nickname:<10} {status_text:<6}")
        print("-" * 50)
        print("\n注意：测试用户使用明文密码，仅用于测试环境！")

    except Exception as e:
        print(f"✗ 插入测试用户失败: {e}")
        conn.rollback()


if __name__ == "__main__":
    create_database()
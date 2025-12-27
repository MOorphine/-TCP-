# -*- coding: utf-8 -*-
import pymysql


def verify_database():
    """
    验证数据库连接和表结构
    """
    print("=" * 60)
    print("【聊天室数据库验证工具】")
    print("=" * 60)

    MYSQL_CONFIG = {
        "host": "127.0.0.1",
        "port": 3306,
        "user": "root",
        "password": input("请输入MySQL密码: ").strip(),
        "database": "chat_room_db",
        "charset": "utf8mb4",
    }

    try:
        print("正在连接数据库...")
        conn = pymysql.connect(**MYSQL_CONFIG)
        cursor = conn.cursor()
        print("✓ 数据库连接成功")

        # 1. 检查表结构
        print("\n1. 检查表结构...")

        tables_to_check = ['user', 'tcp_message_log']

        for table in tables_to_check:
            cursor.execute(f"SHOW TABLES LIKE '{table}'")
            if cursor.fetchone():
                print(f"   ✓ {table} 表存在")

                # 检查表结构
                cursor.execute(f"DESCRIBE {table}")
                columns = cursor.fetchall()
                print(f"     字段数: {len(columns)}")

                # 显示前几个字段
                print("     主要字段:")
                for col in columns[:5]:  # 显示前5个字段
                    print(f"       - {col[0]}: {col[1]}")
                if len(columns) > 5:
                    print(f"       ... 还有 {len(columns) - 5} 个字段")
            else:
                print(f"   ✗ {table} 表不存在")

        # 2. 检查数据量
        print("\n2. 检查数据量...")

        cursor.execute("SELECT COUNT(*) FROM `user`")
        user_count = cursor.fetchone()[0]
        print(f"   user 表记录数: {user_count}")

        cursor.execute("SELECT COUNT(*) FROM tcp_message_log")
        log_count = cursor.fetchone()[0]
        print(f"   tcp_message_log 表记录数: {log_count}")

        # 3. 检查用户状态
        print("\n3. 检查用户状态...")

        cursor.execute("SELECT status, COUNT(*) FROM `user` GROUP BY status")
        status_counts = cursor.fetchall()

        for status, count in status_counts:
            status_text = "启用" if status == 1 else "禁用"
            print(f"   {status_text}用户: {count} 个")

        # 4. 检查最近的消息
        print("\n4. 最近的消息记录...")

        cursor.execute("""
            SELECT id, client_ip, client_port, 
                   SUBSTRING(send_msg, 1, 30) as short_msg, 
                   send_time
            FROM tcp_message_log 
            ORDER BY send_time DESC 
            LIMIT 3
        """)

        recent_messages = cursor.fetchall()
        if recent_messages:
            print("   最新的3条消息:")
            for msg in recent_messages:
                id, ip, port, short_msg, send_time = msg
                time_str = send_time.strftime("%Y-%m-%d %H:%M")
                print(f"     ID:{id} {ip}:{port} '{short_msg}...' ({time_str})")
        else:
            print("   暂无消息记录")

        # 5. 数据库版本和字符集
        print("\n5. 数据库信息...")

        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()[0]
        print(f"   MySQL版本: {version}")

        cursor.execute("SHOW VARIABLES LIKE 'character_set_database'")
        charset = cursor.fetchone()[1]
        print(f"   数据库字符集: {charset}")

        # 总结
        print("\n" + "=" * 60)
        print("【验证总结】")

        all_tables_exist = all(table in [t[0] for t in cursor.execute("SHOW TABLES")]
                               for table in tables_to_check)

        if all_tables_exist and user_count > 0:
            print("✓ 数据库验证通过，聊天室可以正常运行")
            print(f"✓ 总用户数: {user_count}")
            print(f"✓ 消息记录数: {log_count}")
        elif all_tables_exist:
            print("⚠ 表结构正常，但用户表为空")
            print("建议运行数据库初始化脚本插入测试用户")
        else:
            print("✗ 数据库表不完整")
            print("请运行数据库初始化脚本创建表结构")

        print("=" * 60)

    except pymysql.Error as e:
        print(f"✗ 数据库连接失败: {e}")
        print("\n可能的原因:")
        print("  1. MySQL服务未启动")
        print("  2. 数据库用户/密码错误")
        print("  3. 数据库 'chat_room_db' 不存在")
        print("\n解决方案:")
        print("  运行 create_database.py 创建数据库")
    except Exception as e:
        print(f"✗ 验证过程中出现错误: {e}")
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()


if __name__ == "__main__":
    verify_database()
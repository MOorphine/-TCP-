import tkinter as tk
from tkinter import scrolledtext, messagebox, Listbox, Scrollbar, Frame, Label, filedialog, Menu
from PIL import Image, ImageTk  # 用于图像处理
import websocket  # 用于WebSocket通信
import threading  # 用于多线程处理
import json  # 用于JSON数据处理
import os  # 用于文件系统操作
import base64  # 用于文件的base64编码
import io  # 用于字节流处理
import requests  # 用于HTTP请求（文件上传）
import time  # 用于时间相关操作
from datetime import datetime  # 用于日期时间处理


class ChatApp:
    """聊天应用主类，负责UI创建、WebSocket通信和业务逻辑处理"""

    def __init__(self, root):
        """初始化聊天应用

        Args:
            root: Tkinter主窗口对象
        """
        self.root = root
        self.root.title("聊天室")  # 设置窗口标题
        self.root.geometry("1000x650")  # 设置窗口初始大小
        self.root.configure(bg="#f0f0f0")  # 设置背景色

        # 初始化状态变量
        self.ws = None  # WebSocket连接对象
        self.connected = False  # WebSocket连接状态
        self.logged_in = False  # 登录状态
        self.username = ""  # 当前户名
        self.avatar = ""  # 头像文件名
        self.chat_mode = "public"  # 聊天模式：public(群聊)或private(私聊)
        self.private_target = None  # 私聊目标用户

        # 头像相关配置
        self.avatar_dir = "avatars"  # 头像存储目录
        self.avatar_dir = "avatars"  # 头像存储目录
        self.init_avatar_env()  # 初始化头像环境
        self.avatar_list = self.load_avatars()  # 加载可用头像列表
        self.selected_idx = 0  # 当前选中的头像索引

        # 表情列表
        self.emojis = ["😀", "😁", "😂", "😃", "😄", "😅", "😆", "😉", "😊", "😋", "😎", "😍", "😘", "🥰", "😗", "😙",
                       "😚", "🙂", "🤗", "🤩", "🤔", "🤨", "😐", "😑", "😶", "🙄", "😏", "😣", "😥", "😮", "😴", "😌",
                       "😛", "😜", "😝", "🤤", "😒", "😓", "😔", "😕"]

        # 创建UI组件
        self.create_login_ui()  # 创建登录界面
        self.create_chat_ui()  # 创建聊天界面
        self.show_login()  # 默认显示登录界面

        # 连接WebSocket服务器
        self.connect_ws()

    def init_avatar_env(self):
        """初始化头像环境，确保头像目录存在并创建默认头像"""
        # 创建头像目录（如果不存在）
        os.makedirs(self.avatar_dir, exist_ok=True)
        # 默认头像路径
        default = os.path.join(self.avatar_dir, "default.png")
        # 如果默认头像不存在，创建一个灰色的默认头像
        if not os.path.exists(default):
            img = Image.new("RGB", (100, 100), (200, 200, 200))
            img.save(default)

    def load_avatars(self):
        """加载头像目录中的所有图片文件作为可选头像

        Returns:
            list: 头像文件名列表
        """
        # 获取头像目录中所有图片文件
        avatars = [f for f in os.listdir(self.avatar_dir)
                   if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif"))]
        # 如果没有头像，返回默认头像
        return avatars if avatars else ["default.png"]

    def get_avatar_path(self, filename):
        """获取头像的完整路径

        Args:
            filename: 头像文件名

        Returns:
            str: 头像的完整路径，若不存在则返回默认头像路径
        """
        if not filename:
            return os.path.join(self.avatar_dir, "default.png")
        path = os.path.join(self.avatar_dir, filename)
        return path if os.path.exists(path) else os.path.join(self.avatar_dir, "default.png")

    def resize_image(self, path, size):
        """调整图片大小

        Args:
            path: 图片路径
            size: 目标尺寸 (width, height)

        Returns:
            ImageTk.PhotoImage: 调整后的图片对象
        """
        try:
            img = Image.open(path)
            # 使用LANCZOS算法调整大小（高质量缩放）
            img = img.resize(size, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(img)
        except:
            # 处理异常，返回一个灰色图片
            img = Image.new("RGB", size, (200, 200, 200))
            return ImageTk.PhotoImage(img)

    def create_login_ui(self):
        """创建登录界面UI组件"""
        # 登录主框架
        self.login_frame = Frame(self.root, bg="#f0f0f0", padx=50, pady=30)

        # 标题
        Label(self.login_frame, text="聊天室登录", font=("微软雅黑", 24, "bold"),
              fg="#2196F3", bg="#f0f0f0").pack(pady=(0, 30))

        # 登录面板
        panel = Frame(self.login_frame, bg="white", bd=2, relief=tk.GROOVE)
        panel.pack(pady=20)

        # 左侧头像选择区域
        left = Frame(panel, bg="white", padx=20, pady=20, width=180, height=250)
        left.grid(row=0, column=0, sticky="ns")
        left.grid_propagate(False)  # 保持固定大小

        Label(left, text="选择头像", font=("微软雅黑", 12), bg="white").pack(pady=(0, 10))
        # 头像显示标签
        self.avatar_label = Label(left, bg="white", bd=1, relief=tk.SUNKEN, width=100, height=100)
        self.avatar_label.pack(pady=(0, 15))

        # 头像切换按钮
        btn_frame = Frame(left, bg="white")
        btn_frame.pack()
        tk.Button(btn_frame, text="◀", command=self.prev_avatar,
                  font=("微软雅黑", 10), width=6).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="▶", command=self.next_avatar,
                  font=("微软雅黑", 10), width=6).pack(side=tk.LEFT, padx=2)

        # 右侧登录表单区域
        right = Frame(panel, bg="white", padx=30, pady=30, width=250)
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)  # 保持固定大小

        # 用户名输入
        Label(right, text="用户名", font=("微软雅黑", 11), bg="white").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        self.user_entry = tk.Entry(right, font=("微软雅黑", 11), width=20)
        self.user_entry.grid(row=1, column=0, pady=(0, 15))

        # 密码输入
        Label(right, text="密码", font=("微软雅黑", 11), bg="white").grid(row=2, column=0, sticky=tk.W, pady=(0, 5))
        self.pass_entry = tk.Entry(right, font=("微软雅黑", 11), width=20, show="*")
        self.pass_entry.grid(row=3, column=0, pady=(0, 20))

        # 登录按钮
        self.login_btn = tk.Button(right, text="登录", command=self.login,
                                   font=("微软雅黑", 12, "bold"), bg="#2196F3",
                                   fg="white", width=12, height=1, state=tk.DISABLED)
        self.login_btn.grid(row=4, column=0)

        # 状态提示
        self.status_label = Label(self.login_frame, text="正在连接...",
                                  font=("微软雅黑", 10), fg="#FF9800", bg="#f0f0f0")
        self.status_label.pack(pady=10)

        # 更新显示当前选中的头像
        self.update_avatar()

    def prev_avatar(self):
        """切换到上一个头像"""
        if self.avatar_list:
            # 循环切换到上一个头像
            self.selected_idx = (self.selected_idx - 1) % len(self.avatar_list)
            self.update_avatar()

    def next_avatar(self):
        """切换到下一个头像"""
        if self.avatar_list:
            # 循环切换到下一个头像
            self.selected_idx = (self.selected_idx + 1) % len(self.avatar_list)
            self.update_avatar()

    def update_avatar(self):
        """更新显示当前选中的头像"""
        if self.avatar_list:
            self.avatar = self.avatar_list[self.selected_idx]
            # 调整头像大小并显示
            img = self.resize_image(self.get_avatar_path(self.avatar), (100, 100))
            self.avatar_label.config(image=img)
            self.avatar_label.image = img  # 保持引用，防止被垃圾回收

    def create_chat_ui(self):
        """创建聊天界面UI组件"""
        # 聊天主框架
        self.chat_frame = Frame(self.root, bg="#f0f0f0")

        # 主分隔窗格
        main_paned = tk.PanedWindow(self.chat_frame, orient=tk.HORIZONTAL, sashwidth=6)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 左侧用户列表区域
        left = Frame(main_paned, bg="white", bd=2, relief=tk.GROOVE, width=180)
        main_paned.add(left)

        # 聊天模式切换按钮（群聊/私聊）
        self.mode_btn = tk.Button(left, text="群聊", command=self.toggle_mode,
                                  font=("微软雅黑", 11), bg="#2196F3", fg="white",
                                  width=12, pady=5)
        self.mode_btn.pack(pady=10)

        # 私聊目标显示
        self.target_label = Label(left, text="", font=("微软雅黑", 10),
                                  bg="white", fg="#666")
        self.target_label.pack(pady=(0, 10))

        # 在线用户标题
        Label(left, text="在线用户", font=("微软雅黑", 12, "bold"),
              bg="#4CAF50", fg="white").pack(fill=tk.X, pady=5)

        # 用户列表区域
        list_frame = Frame(left, bg="white")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 滚动条
        scroll = Scrollbar(list_frame)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # 用户列表
        self.user_list = Listbox(list_frame, yscrollcommand=scroll.set,
                                 font=("微软雅黑", 10), bg="white", bd=0)
        self.user_list.pack(fill=tk.BOTH, expand=True)
        # 绑定右键菜单
        self.user_list.bind("<Button-3>", self.show_context_menu)
        scroll.config(command=self.user_list.yview)

        # 右侧聊天区域
        right = Frame(main_paned, bg="white", bd=2, relief=tk.GROOVE)
        main_paned.add(right, minsize=500)  # 设置最小宽度

        # 用户信息栏
        user_bar = Frame(right, bg="#2196F3")
        user_bar.pack(fill=tk.X)

        # 个人头像
        self.my_avatar = Label(user_bar, bg="#2196F3")
        self.my_avatar.pack(side=tk.LEFT, padx=10, pady=8)

        # 用户名显示
        self.user_info = Label(user_bar, text="未登录", font=("微软雅黑", 12, "bold"),
                               fg="white", bg="#2196F3")
        self.user_info.pack(side=tk.LEFT, padx=(0, 10), pady=8)

        # 聊天内容区域
        chat_frame = Frame(right, bg="white")
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 聊天文本显示区域
        self.chat_text = scrolledtext.ScrolledText(chat_frame, wrap=tk.WORD,
                                                   font=("微软雅黑", 11), bg="#f9f9f9",
                                                   state=tk.DISABLED)
        self.chat_text.pack(fill=tk.BOTH, expand=True)

        # 发送区域
        send_frame = Frame(right, bg="white", bd=1, relief=tk.GROOVE)
        send_frame.pack(fill=tk.X, padx=10, pady=(0, 10))

        # 工具按钮区域
        tool_frame = Frame(send_frame, bg="white")
        tool_frame.pack(fill=tk.X, padx=8, pady=(8, 0))

        # 表情按钮
        tk.Button(tool_frame, text="😀 表情", command=self.show_emojis,
                  font=("微软雅黑", 9), width=8).pack(side=tk.LEFT, padx=2)
        # 图片按钮
        tk.Button(tool_frame, text="📷 图片", command=self.select_image,
                  font=("微软雅黑", 9), width=8).pack(side=tk.LEFT, padx=2)
        # 文件按钮
        tk.Button(tool_frame, text="📁 文件", command=self.select_file,
                  font=("微软雅黑", 9), width=8).pack(side=tk.LEFT, padx=2)

        # 消息输入框
        self.msg_input = tk.Text(send_frame, height=3, wrap=tk.WORD,
                                 font=("微软雅黑", 11), bd=1, relief=tk.SUNKEN)
        self.msg_input.pack(fill=tk.X, padx=8, pady=8)

        # 发送按钮区域
        btn_frame = Frame(send_frame, bg="white")
        btn_frame.pack(fill=tk.X, padx=8, pady=(0, 8))

        # 刷新历史按钮
        tk.Button(btn_frame, text="刷新历史", command=self.refresh_history,
                  bg="#FF9800", fg="white", font=("微软雅黑", 10), width=8).pack(side=tk.LEFT, padx=2)
        # 发送按钮
        self.send_btn = tk.Button(btn_frame, text="发送", command=self.send_msg,
                                  bg="#4CAF50", fg="white", font=("微软雅黑", 11), width=10)
        self.send_btn.pack(side=tk.LEFT, padx=2)
        # 退出按钮
        tk.Button(btn_frame, text="退出", command=self.logout,
                  bg="#F44336", fg="white", font=("微软雅黑", 11), width=10).pack(side=tk.RIGHT)

    def toggle_mode(self):
        """切换聊天模式（群聊/私聊）"""
        # 切换模式
        self.chat_mode = "private" if self.chat_mode == "public" else "public"
        # 更新按钮显示
        self.mode_btn.config(text="私聊" if self.chat_mode == "private" else "群聊",
                             bg="#E91E63" if self.chat_mode == "private" else "#2196F3")
        # 重置私聊目标
        self.target_label.config(text="")
        self.private_target = None
        # 清空聊天区域并显示当前模式
        self.chat_text.config(state=tk.NORMAL)
        self.chat_text.delete(1.0, tk.END)
        self.chat_text.insert(tk.END, f"=== {'私聊' if self.chat_mode == 'private' else '群聊'}模式 ===\n")
        self.chat_text.config(state=tk.DISABLED)

    def show_context_menu(self, event):
        """显示右键菜单（用于选择私聊对象）

        Args:
            event: 鼠标事件对象
        """
        # 获取鼠标位置对应的列表项
        index = self.user_list.nearest(event.y)
        if index < 0:
            return

        # 解析用户名
        item = self.user_list.get(index)
        if not item or item.strip() == "" or "在线用户" in item:
            return

        username = item.strip()
        # 清理用户名中的特殊标记
        if "👤" in username:
            username = username.replace("👤", "").strip()
        if "." in username:
            username = username.split(".")[1].strip()

        # 不能和自己私聊
        if username == self.username:
            return

        # 创建右键菜单
        menu = Menu(self.root, tearoff=0)
        menu.add_command(label=f"与 {username} 私聊",
                         command=lambda: self.start_private(username))
        menu.add_separator()
        menu.add_command(label="取消")
        # 显示菜单
        menu.tk_popup(event.x_root, event.y_root)

    def start_private(self, target):
        """开始与指定用户的私聊

        Args:
            target: 目标用户名
        """
        self.chat_mode = "private"
        self.private_target = target
        # 更新UI显示
        self.mode_btn.config(text="私聊", bg="#E91E63")
        self.target_label.config(text=f"私聊: {target}")
        # 清空聊天区域并显示私聊信息
        self.chat_text.config(state=tk.NORMAL)
        self.chat_text.delete(1.0, tk.END)
        self.chat_text.insert(tk.END, f"=== 与 {target} 的私聊 ===\n")
        self.chat_text.config(state=tk.DISABLED)
        # 获取聊天历史
        self.get_history(target)

    def get_history(self, target):
        """获取与目标用户的聊天历史

        Args:
            target: 目标用户名（空表示群聊历史）
        """
        if not self.connected or not self.logged_in:
            return

        try:
            # 发送获取历史消息请求
            self.ws.send(json.dumps({
                "type": "get_history",
                "target_user": target,
                "limit": 50  # 最多获取50条
            }))
        except:
            pass

    def show_emojis(self):
        """显示表情选择窗口"""
        # 如果表情窗口已存在则关闭
        if hasattr(self, 'emoji_win') and self.emoji_win.winfo_exists():
            self.emoji_win.destroy()

        # 创建表情窗口
        self.emoji_win = tk.Toplevel(self.root)
        self.emoji_win.title("表情")
        self.emoji_win.geometry("300x250")
        # 定位窗口位置
        x = self.root.winfo_rootx() + self.msg_input.winfo_x() + 50
        y = self.root.winfo_rooty() + self.msg_input.winfo_y() - 250
        self.emoji_win.geometry(f"+{x}+{y}")

        # 表情按钮区域
        frame = Frame(self.emoji_win)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 显示表情按钮（最多40个）
        for i, emoji in enumerate(self.emojis[:40]):
            row, col = divmod(i, 8)  # 每行显示8个表情
            btn = tk.Button(frame, text=emoji, font=("Segoe UI Emoji", 14),
                            command=lambda e=emoji: self.insert_emoji(e),
                            width=3, height=1)
            btn.grid(row=row, column=col, padx=2, pady=2)

    def insert_emoji(self, emoji):
        """在输入框中插入表情

        Args:
            emoji: 表情符号
        """
        self.msg_input.insert(tk.INSERT, emoji)
        self.msg_input.focus()  # 保持输入框焦点
        # 关闭表情窗口
        if hasattr(self, 'emoji_win'):
            self.emoji_win.destroy()

    def select_image(self):
        """选择并上传图片"""
        # 打开文件选择对话框
        filepath = filedialog.askopenfilename(
            title="选择图片",
            filetypes=[
                ("图片文件", "*.jpg *.jpeg *.png *.gif *.bmp *.webp"),
                ("所有文件", "*.*")
            ]
        )
        if not filepath:
            return  # 用户取消选择

        try:
            # 检查文件大小
            file_size = os.path.getsize(filepath)
            if file_size > 50 * 1024 * 1024:  # 50MB
                # 大文件询问用户是否继续
                if not messagebox.askyesno("提示", f"图片较大({file_size // 1024}KB)，是否继续上传？"):
                    return

            # 显示上传状态
            self.status_label.config(text="正在上传图片...", fg="#FF9800")
            self.root.update()

            # 读取文件并上传
            with open(filepath, 'rb') as f:
                files = {'file': (os.path.basename(filepath), f)}
                data = {
                    'username': self.username,
                    'chat_mode': self.chat_mode,
                    'target_user': self.private_target if self.chat_mode == 'private' else ''
                }

                try:
                    # 尝试通过HTTP上传
                    response = requests.post("http://127.0.0.1:8000/api/upload_image",
                                             files=files, data=data, timeout=30)
                    if response.status_code == 200:
                        result = response.json()
                        if result.get('status') == 'success':
                            # 上传成功，发送图片消息
                            self.send_file_message(result['url'], result['filename'], "image")
                            self.status_label.config(text="图片上传成功", fg="#4CAF50")
                        else:
                            messagebox.showerror("上传失败", result.get('message', '未知错误'))
                            self.status_label.config(text="", fg="#f0f0f0")
                    else:
                        messagebox.showerror("上传失败", f"服务器错误: {response.status_code}")
                        self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.ConnectionError:
                    # HTTP上传失败，尝试通过WebSocket直接发送
                    self.send_file_via_websocket(filepath, "image")
                    self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.Timeout:
                    messagebox.showerror("错误", "上传超时")
                    self.status_label.config(text="", fg="#f0f0f0")
        except Exception as e:
            messagebox.showerror("错误", f"处理图片失败: {e}")
            self.status_label.config(text="", fg="#f0f0f0")

    def select_file(self):
        """选择并上传文件"""
        # 打开文件选择对话框
        filepath = filedialog.askopenfilename(
            title="选择文件",
            filetypes=[("所有文件", "*.*")]
        )
        if not filepath:
            return  # 用户取消选择

        try:
            # 检查文件大小
            file_size = os.path.getsize(filepath)
            if file_size > 50 * 1024 * 1024:  # 50MB
                # 大文件询问用户是否继续
                if not messagebox.askyesno("提示", f"文件较大({file_size // 1024}KB)，是否继续上传？"):
                    return

            # 显示上传状态
            self.status_label.config(text="正在上传文件...", fg="#FF9800")
            self.root.update()

            # 读取文件并上传
            with open(filepath, 'rb') as f:
                files = {'file': (os.path.basename(filepath), f)}
                data = {
                    'username': self.username,
                    'chat_mode': self.chat_mode,
                    'target_user': self.private_target if self.chat_mode == 'private' else ''
                }

                try:
                    # 尝试通过HTTP上传
                    response = requests.post("http://127.0.0.1:8000/api/upload_file",
                                             files=files, data=data, timeout=30)
                    if response.status_code == 200:
                        result = response.json()
                        if result.get('status') == 'success':
                            # 上传成功，发送文件消息
                            self.send_file_message(result['url'], result['filename'], "file")
                            self.status_label.config(text="文件上传成功", fg="#4CAF50")
                        else:
                            messagebox.showerror("上传失败", result.get('message', '未知错误'))
                            self.status_label.config(text="", fg="#f0f0f0")
                    else:
                        messagebox.showerror("上传失败", f"服务器错误: {response.status_code}")
                        self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.ConnectionError:
                    # HTTP上传失败，尝试通过WebSocket直接发送
                    self.send_file_via_websocket(filepath, "file")
                    self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.Timeout:
                    messagebox.showerror("错误", "上传超时")
                    self.status_label.config(text="", fg="#f0f0f0")
        except Exception as e:
            messagebox.showerror("错误", f"处理文件失败: {e}")
            self.status_label.config(text="", fg="#f0f0f0")

    def send_file_message(self, file_url, filename, file_type):
        """发送文件/图片消息（基于URL）

        Args:
            file_url: 文件URL
            filename: 文件名
            file_type: 文件类型（"image"或"file"）
        """
        if not self.connected or not self.logged_in:
            messagebox.showwarning("提示", "请先登录")
            return

        # 构建消息内容
        if self.chat_mode == "public":
            req = {
                "type": "send_public",
                "content": file_url,
                "msg_type": file_type,
                "avatar": self.avatar,
                "extra": {
                    "filename": filename,
                    "url": file_url,
                    "type": "url"
                }
            }
        elif self.chat_mode == "private" and self.private_target:
            req = {
                "type": "send_private",
                "receiver": self.private_target,
                "content": file_url,
                "msg_type": file_type,
                "avatar": self.avatar,
                "extra": {
                    "filename": filename,
                    "url": file_url,
                    "type": "url"
                }
            }
        else:
            messagebox.showwarning("提示", "请先选择私聊对象")
            return

        try:
            # 发送消息
            self.ws.send(json.dumps(req))
            # 在本地显示文件消息
            self.display_file("我", file_url, filename, file_type,
                              is_self=True, is_private=(self.chat_mode == "private"))
        except Exception as e:
            messagebox.showerror("错误", f"发送失败: {e}")

    def send_file_via_websocket(self, filepath, file_type):
        """通过WebSocket直接发送文件（base64编码）

        Args:
            filepath: 文件路径
            file_type: 文件类型（"image"或"file"）
        """
        try:
            # 读取文件并进行base64编码
            with open(filepath, 'rb') as f:
                file_data = base64.b64encode(f.read()).decode('utf-8')

            filename = os.path.basename(filepath)
            file_ext = os.path.splitext(filename)[1]

            # 构建消息内容
            if self.chat_mode == "public":
                req = {
                    "type": "send_public",
                    "content": f"data:application/octet-stream;base64,{file_data[:100]}...",
                    "msg_type": file_type,
                    "avatar": self.avatar,
                    "extra": {
                        "filename": filename,
                        "data": file_data,
                        "type": "base64",
                        "file_ext": file_ext
                    }
                }
            elif self.chat_mode == "private" and self.private_target:
                req = {
                    "type": "send_private",
                    "receiver": self.private_target,
                    "content": f"data:application/octet-stream;base64,{file_data[:100]}...",
                    "msg_type": file_type,
                    "avatar": self.avatar,
                    "extra": {
                        "filename": filename,
                        "data": file_data,
                        "type": "base64",
                        "file_ext": file_ext
                    }
                }

            # 发送消息
            self.ws.send(json.dumps(req))
        except Exception as e:
            messagebox.showerror("错误", f"发送文件失败: {e}")

    def show_file(self, file_url, sender, filename):
        """显示文件信息并提供下载功能

        Args:
            file_url: 文件URL
            sender: 发送者
            filename: 文件名
        """
        try:
            # 创建文件显示窗口
            file_window = tk.Toplevel(self.root)
            file_window.title(f"文件 - {filename} (来自: {sender})")
            file_window.geometry("400x200")
            # 定位窗口
            x = self.root.winfo_rootx() + 50
            y = self.root.winfo_rooty() + 50
            file_window.geometry(f"+{x}+{y}")

            # 文件信息区域
            info_frame = tk.Frame(file_window)
            info_frame.pack(pady=20)
            tk.Label(info_frame, text=f"文件名: {filename}", font=("微软雅黑", 12)).pack(pady=5)
            tk.Label(info_frame, text=f"发送者: {sender}", font=("微软雅黑", 12)).pack(pady=5)
            tk.Label(info_frame, text="点击下方按钮下载文件", font=("微软雅黑", 10), fg="gray").pack(pady=10)

            # 下载按钮
            tk.Button(file_window, text="下载文件",
                      command=lambda: self.download_file(file_url, filename),
                      font=("微软雅黑", 11), width=15).pack(pady=10)
            # 关闭按钮
            tk.Button(file_window, text="关闭", command=file_window.destroy,
                      font=("微软雅黑", 11), width=15).pack()
        except Exception as e:
            messagebox.showerror("错误", f"显示文件失败: {e}")

    def download_file(self, file_url, filename):
        """下载文件

        Args:
            file_url: 文件URL
            filename: 文件名
        """
        try:
            # 处理本地文件路径
            if file_url.startswith('/uploads/'):
                filepath = file_url[1:]  # 去除开头的'/'
                if not os.path.exists(filepath):
                    filepath = os.path.join(os.getcwd(), file_url[1:])

                if os.path.exists(filepath):
                    import shutil
                    # 询问保存路径
                    dest_path = filedialog.asksaveasfilename(
                        defaultextension=os.path.splitext(filename)[1],
                        initialfile=filename)
                    if dest_path:
                        # 复制文件
                        shutil.copy2(filepath, dest_path)
                        messagebox.showinfo("成功", f"文件已保存到: {dest_path}")
                else:
                    messagebox.showerror("错误", "文件不存在")
            else:
                messagebox.showerror("错误", "无法下载该文件")
        except Exception as e:
            messagebox.showerror("错误", f"下载失败: {e}")

    def connect_ws(self):
        """连接到WebSocket服务器"""
        try:
            # 创建WebSocket应用
            self.ws = websocket.WebSocketApp(
                "ws://127.0.0.1:8000/ws/chat",
                on_message=self.on_message,  # 消息处理回调
                on_error=self.on_error,  # 错误处理回调
                on_close=self.on_close,  # 连接关闭回调
                on_open=self.on_open  # 连接打开回调
            )
            # 在新线程中运行WebSocket
            threading.Thread(target=self.ws.run_forever, daemon=True).start()
        except Exception as e:
            self.status_label.config(text=f"连接失败: {e}", fg="#F44336")

    def on_open(self, ws):
        """WebSocket连接打开时的回调

        Args:
            ws: WebSocket对象
        """
        self.connected = True
        self.status_label.config(text="已连接，可以登录", fg="#4CAF50")
        self.login_btn.config(state=tk.NORMAL)  # 启用登录按钮

    def on_close(self, ws, code, msg):
        """WebSocket连接关闭时的回调

        Args:
            ws: WebSocket对象
            code: 关闭代码
            msg: 关闭消息
        """
        self.connected = False
        self.logged_in = False
        self.username = ""
        self.status_label.config(text="连接断开", fg="#F44336")
        self.login_btn.config(state=tk.DISABLED)  # 禁用登录按钮
        self.show_login()  # 切换到登录界面

    def on_error(self, ws, error):
        """WebSocket错误时的回调

        Args:
            ws: WebSocket对象
            error: 错误信息
        """
        self.status_label.config(text=f"连接错误: {error}", fg="#F44336")
        self.login_btn.config(state=tk.DISABLED)  # 禁用登录按钮

    def on_message(self, ws, message):
        """处理接收到的WebSocket消息

        Args:
            ws: WebSocket对象
            message: 接收到的消息
        """
        try:
            data = json.loads(message)
            msg_type = data.get("type", "")

            # 处理在线用户列表更新
            if msg_type == "online_users":
                self.update_user_list(data.get("data", []))

            # 处理群聊消息
            elif msg_type == "public_msg":
                sender = data.get("sender", "")
                content = data.get("content", "")
                msg_type_val = data.get("msg_type", "text")
                extra = data.get("extra", {})

                if msg_type_val in ["image", "file"]:
                    if extra and 'url' in extra:
                        file_url = extra['url']
                        filename = extra.get('filename', '文件')
                        self.display_file(sender, file_url, filename, msg_type_val, False, False)
                    else:
                        self.display_msg(sender, content, False, False, msg_type_val, extra)
                else:
                    self.display_msg(sender, content, False, False, msg_type_val, extra)

            # 处理私聊消息
            elif msg_type == "private_msg":
                sender = data.get("sender", "")
                content = data.get("content", "")
                is_self = data.get("is_self", False)
                msg_type_val = data.get("msg_type", "text")
                extra = data.get("extra", {})

                if msg_type_val in ["image", "file"]:
                    if extra and 'url' in extra:
                        file_url = extra['url']
                        filename = extra.get('filename', '文件')
                        if is_self:
                            self.display_file("我", file_url, filename, msg_type_val, True, True)
                        else:
                            self.display_file(sender, file_url, filename, msg_type_val, False, True)
                    else:
                        if is_self:
                            self.display_msg("我", content, True, True, msg_type_val, extra)
                        else:
                            self.display_msg(sender, content, False, True, msg_type_val, extra)
                else:
                    if is_self:
                        self.display_msg("我", content, True, True, msg_type_val, extra)
                    else:
                        self.display_msg(sender, content, False, True, msg_type_val, extra)

            # 处理登录响应
            elif msg_type == "login_response":
                if data.get("status") == "success":
                    self.logged_in = True
                    self.username = data.get("username", "")
                    self.avatar = data.get("avatar", "")
                    self.show_chat()  # 切换到聊天界面

            # 处理历史消息
            elif msg_type in ["history_all", "history_public", "history_private"]:
                self.display_history(data)

            # 处理最近联系人（预留）
            elif msg_type == "recent_contacts":
                pass

            # 处理错误或警告消息
            elif msg_type in ["error", "warning"]:
                messagebox.showwarning("提示", data.get("msg", ""))

        except Exception as e:
            print(f"消息处理错误: {e}")

    def update_user_list(self, users):
        """更新在线用户列表

        Args:
            users: 用户列表数据
        """

        def _update():
            # 清空列表
            self.user_list.delete(0, tk.END)

            if not users:
                self.user_list.insert(tk.END, "  暂无在线用户")
                return

            # 显示用户数量
            count = len(users)
            self.user_list.insert(tk.END, f" 在线用户 ({count}人)")
            self.user_list.insert(tk.END, "")

            # 显示每个用户
            for i, user in enumerate(users, 1):
                username = user.get("username", f"用户{i}")
                display = f"  {i}. {username}"
                # 标记当前登录用户
                if username == self.username:
                    display += " 👤"
                self.user_list.insert(tk.END, display)

        # 在主线程中更新UI
        self.root.after(0, _update)

    def display_msg(self, sender, content, is_self=False, is_private=False, msg_type="text", extra=None):
        """在聊天区域显示文本消息

        Args:
            sender: 发送者
            content: 消息内容
            is_self: 是否是自己发送的消息
            is_private: 是否是私聊消息
            msg_type: 消息类型
            extra: 额外信息
        """

        def _display():
            # 启用文本区域编辑
            self.chat_text.config(state=tk.NORMAL)

            # 获取当前时间
            time_str = datetime.now().strftime("%H:%M:%S")

            # 构建消息前缀
            if is_private:
                prefix = f"{time_str} 【{sender}】[私]: "
            else:
                prefix = f"{time_str} 【{sender}】: "

            # 插入消息
            self.chat_text.insert(tk.END, prefix + content + "\n")
            # 滚动到底部
            self.chat_text.see(tk.END)
            # 禁用编辑
            self.chat_text.config(state=tk.DISABLED)

        # 在主线程中更新UI
        self.root.after(0, _display)

    def display_file(self, sender, file_url, filename, file_type, is_self=False, is_private=False):
        """在聊天区域显示文件/图片消息

        Args:
            sender: 发送者
            file_url: 文件URL
            filename: 文件名
            file_type: 文件类型（"image"或"file"）
            is_self: 是否是自己发送的消息
            is_private: 是否是私聊消息
        """

        def _display():
            # 启用文本区域编辑
            self.chat_text.config(state=tk.NORMAL)

            # 获取当前时间
            time_str = datetime.now().strftime("%H:%M:%S")

            # 构建消息前缀
            if is_private:
                prefix = f"{time_str} 【{sender}】[私]: "
            else:
                prefix = f"{time_str} 【{sender}】: "

            # 插入前缀
            self.chat_text.insert(tk.END, prefix)

            # 构建显示文本
            if file_type == "image":
                display_text = f"[图片: {filename}]"
            else:
                display_text = f"[文件: {filename}]"

            # 插入文件/图片标记
            self.chat_text.insert(tk.END, display_text + "\n")

            # 创建点击标签
            file_tag = f"file_{int(time.time() * 1000)}"  # 生成唯一标签
            # 计算标签位置
            start_idx = self.chat_text.index(f"end - 2 lines linestart + {len(prefix)}c")
            end_idx = self.chat_text.index("end - 1 lines")

            # 添加标签
            self.chat_text.tag_add(file_tag, start_idx, end_idx)
            self.chat_text.tag_config(file_tag, foreground="blue", underline=True)

            # 绑定点击事件
            self.chat_text.tag_bind(file_tag, "<Button-1>",
                                    lambda e, url=file_url, sender=sender, filename=filename:
                                    self.show_file(url, sender, filename) if file_type == "file" else self.show_image(
                                        url, sender, filename))

            # 滚动到底部
            self.chat_text.see(tk.END)
            # 禁用编辑
            self.chat_text.config(state=tk.DISABLED)

        # 在主线程中更新UI
        self.root.after(0, _display)

    def show_image(self, image_url, sender, filename):
        """显示图片

        Args:
            image_url: 图片URL
            sender: 发送者
            filename: 文件名
        """
        try:
            # 创建图片显示窗口
            img_window = tk.Toplevel(self.root)
            img_window.title(f"图片 - {filename} (来自: {sender})")
            img_window.geometry("600x500")
            # 定位窗口
            x = self.root.winfo_rootx() + 50
            y = self.root.winfo_rooty() + 50
            img_window.geometry(f"+{x}+{y}")

            # 加载图片
            if image_url.startswith('/uploads/'):
                # 本地文件路径
                filepath = image_url[1:]
                if not os.path.exists(filepath):
                    filepath = os.path.join(os.getcwd(), image_url[1:])

                if os.path.exists(filepath):
                    img = Image.open(filepath)
                else:
                    raise FileNotFoundError(f"图片文件不存在: {image_url}")
            elif image_url.startswith('data:image'):
                # base64编码的图片
                image_data = image_url.split(',', 1)[1]
                img_bytes = base64.b64decode(image_data)
                img = Image.open(io.BytesIO(img_bytes))
            else:
                messagebox.showerror("错误", f"不支持的图片URL格式: {image_url}")
                return

            # 调整图片大小（保持比例）
            width, height = img.size
            max_width, max_height = 550, 400  # 最大显示尺寸

            if width > max_width or height > max_height:
                ratio = min(max_width / width, max_height / height)
                new_size = (int(width * ratio), int(height * ratio))
                img = img.resize(new_size, Image.Resampling.LANCZOS)

            # 显示图片
            photo = ImageTk.PhotoImage(img)
            img_label = tk.Label(img_window, image=photo)
            img_label.image = photo  # 保持引用
            img_label.pack(pady=10)

            # 图片信息区域
            info_frame = tk.Frame(img_window)
            info_frame.pack(pady=10)
            tk.Label(info_frame, text=f"发送者: {sender}", font=("微软雅黑", 10)).pack()
            tk.Label(info_frame, text=f"文件名: {filename}", font=("微软雅黑", 10)).pack()
            tk.Label(info_frame, text=f"尺寸: {width} x {height}", font=("微软雅黑", 10)).pack()

            # 关闭按钮
            tk.Button(img_window, text="关闭", command=img_window.destroy,
                      font=("微软雅黑", 11), width=15).pack(pady=10)
        except Exception as e:
            messagebox.showerror("错误", f"显示图片失败: {e}")

    def display_history(self, data):
        """显示历史消息

        Args:
            data: 历史消息数据
        """
        history = data.get("history", [])
        msg_type = data.get("type", "")

        if not history:
            return

        # 启用文本区域编辑
        self.chat_text.config(state=tk.NORMAL)

        # 清除现有内容（如果已有历史标记）
        current_content = self.chat_text.get(1.0, "end-1c")
        if "════════════════" in current_content:
            self.chat_text.delete(1.0, tk.END)

        # 设置历史标题
        if msg_type == "history_public":
            title = "群聊历史消息"
        elif msg_type == "history_private":
            target = data.get("target_user", "")
            title = f"与 {target} 的私聊历史"
        else:
            title = "历史消息"

        # 插入标题
        self.chat_text.insert(tk.END, f"════════════════ {title}（共{len(history)}条） ════════════════\n\n")

        # 插入每条历史消息
        for msg in history:
            time_str = self.format_time(msg.get('created_at'))
            sender = msg.get('sender', '')
            receiver = msg.get('receiver', 'public')
            content = msg.get('content', '')
            msg_type_val = msg.get('msg_type', 'text')
            extra = msg.get('extra', {})

            # 处理发送者显示（自己发送的显示"我"）
            if sender == self.username:
                sender_display = "我"
                is_self = True
            else:
                sender_display = sender
                is_self = False

            # 判断是否为私聊
            is_private = receiver != 'public'

            # 构建消息前缀
            if is_private:
                if is_self:
                    prefix = f"{time_str} 【我】→【{receiver}】: "
                else:
                    prefix = f"{time_str} 【{sender_display}】[私]: "
            else:
                prefix = f"{time_str} 【{sender_display}】: "

            # 处理不同类型的消息
            if msg_type_val in ["image", "file"]:
                self.chat_text.insert(tk.END, prefix)

                # 解析文件信息
                filename = "文件"
                file_url = None
                if extra:
                    if isinstance(extra, dict):
                        filename = extra.get('filename', '文件')
                        file_url = extra.get('url')
                    elif isinstance(extra, str):
                        try:
                            extra_dict = json.loads(extra)
                            filename = extra_dict.get('filename', '文件')
                            file_url = extra_dict.get('url')
                        except:
                            pass

                # 显示文件/图片标记
                if msg_type_val == "image":
                    display_text = f"[图片: {filename}]"
                else:
                    display_text = f"[文件: {filename}]"

                self.chat_text.insert(tk.END, display_text + "\n")

                # 为文件添加点击事件
                if file_url and file_url.startswith('/uploads/'):
                    file_tag = f"file_hist_{msg.get('id', 'unknown')}"
                    start_idx = self.chat_text.index(f"end - 2 lines linestart + {len(prefix)}c")
                    end_idx = self.chat_text.index("end - 1 lines")
                    self.chat_text.tag_add(file_tag, start_idx, end_idx)
                    self.chat_text.tag_config(file_tag, foreground="blue", underline=True)
                    self.chat_text.tag_bind(file_tag, "<Button-1>",
                                            lambda e, url=file_url, sender=sender, filename=filename,
                                                   msg_type_val=msg_type_val:
                                            self.show_file(url, sender,
                                                           filename) if msg_type_val == "file" else self.show_image(url,
                                                                                                                    sender,
                                                                                                                    filename))
            else:
                # 文本消息直接显示
                self.chat_text.insert(tk.END, prefix + content + "\n")

        # 添加历史结束标记
        self.chat_text.insert(tk.END, f"\n{'═' * 60}\n\n")
        self.chat_text.insert(tk.END, f"════════════════ 历史消息结束，开始新对话 ════════════════\n\n")

        # 滚动到底部
        self.chat_text.see(tk.END)
        # 禁用编辑
        self.chat_text.config(state=tk.DISABLED)

    def format_time(self, time_value):
        """格式化时间显示

        Args:
            time_value: 时间值（字符串或datetime对象）

        Returns:
            str: 格式化后的时间字符串
        """
        if not time_value:
            return "未知时间"

        if isinstance(time_value, str):
            try:
                # 处理ISO格式时间
                if 'T' in time_value:
                    dt = datetime.fromisoformat(time_value.replace('Z', '+00:00'))
                # 处理普通日期时间格式
                elif len(time_value) >= 19:
                    dt = datetime.strptime(time_value[:19], "%Y-%m-%d %H:%M:%S")
                else:
                    dt = datetime.now()
                return dt.strftime("%H:%M:%S")
            except:
                # 处理异常情况，返回前8个字符
                return time_value[:8] if len(time_value) >= 8 else time_value

        # 处理datetime对象
        if hasattr(time_value, 'strftime'):
            return time_value.strftime("%H:%M:%S")

        # 其他情况
        return str(time_value)[:8]

    def show_login(self):
        """显示登录界面"""
        self.chat_frame.pack_forget()  # 隐藏聊天界面
        self.login_frame.pack(fill=tk.BOTH, expand=True)  # 显示登录界面
        self.user_entry.focus()  # 焦点设置到用户名输入框

    def show_chat(self):
        """显示聊天界面"""
        self.login_frame.pack_forget()  # 隐藏登录界面
        self.chat_frame.pack(fill=tk.BOTH, expand=True)  # 显示聊天界面

        # 更新用户信息显示
        self.user_info.config(text=self.username)
        # 显示用户头像
        img = self.resize_image(self.get_avatar_path(self.avatar), (40, 40))
        self.my_avatar.config(image=img)
        self.my_avatar.image = img  # 保持引用

        self.msg_input.focus()  # 焦点设置到消息输入框

    def login(self):
        """处理登录逻辑"""
        if not self.connected:
            messagebox.showwarning("提示", "请等待连接成功")
            return

        # 获取用户名和密码
        username = self.user_entry.get().strip()
        password = self.pass_entry.get().strip()

        if not username or not password:
            messagebox.showwarning("提示", "请输入用户名和密码")
            return

        # 构建登录请求
        req = {
            "type": "login",
            "username": username,
            "password": password,
            "avatar": self.avatar
        }

        try:
            # 发送登录请求
            self.ws.send(json.dumps(req))
            self.status_label.config(text="正在登录...", fg="#FF9800")
        except Exception as e:
            messagebox.showerror("错误", f"登录失败: {e}")

    def send_msg(self):
        """发送文本消息"""
        if not self.connected or not self.logged_in:
            messagebox.showwarning("提示", "请先登录")
            return

        # 获取输入的消息
        message = self.msg_input.get("1.0", tk.END).strip()
        if not message:
            return  # 空消息不发送

        # 构建消息内容
        if self.chat_mode == "public":
            req = {
                "type": "send_public",
                "content": message,
                "msg_type": "text",
                "avatar": self.avatar
            }
        elif self.chat_mode == "private" and self.private_target:
            req = {
                "type": "send_private",
                "receiver": self.private_target,
                "content": message,
                "msg_type": "text",
                "avatar": self.avatar
            }
        else:
            messagebox.showwarning("提示", "请先选择私聊对象")
            return

        try:
            # 发送消息
            self.ws.send(json.dumps(req))
            # 清空输入框
            self.msg_input.delete("1.0", tk.END)
        except Exception as e:
            messagebox.showerror("错误", f"发送失败: {e}")

    def refresh_history(self):
        """刷新聊天历史"""
        if not self.connected or not self.logged_in:
            messagebox.showwarning("提示", "请先登录")
            return

        try:
            # 确定目标用户（群聊为空，私聊为目标用户）
            if self.chat_mode == "public":
                target_user = ""
            elif self.chat_mode == "private" and self.private_target:
                target_user = self.private_target
            else:
                messagebox.showwarning("提示", "请先选择私聊对象或切换到群聊模式")
                return

            # 发送获取历史消息请求
            self.ws.send(json.dumps({
                "type": "get_history",
                "target_user": target_user,
                "limit": 50,
                "offset": 0
            }))
        except Exception as e:
            messagebox.showerror("错误", f"刷新失败: {e}")

    def logout(self):
        """处理退出登录"""
        if self.connected:
            try:
                # 发送退出请求
                self.ws.send(json.dumps({"type": "disconnect"}))
            except:
                pass

        # 重置状态
        self.logged_in = False
        self.username = ""
        self.user_entry.delete(0, tk.END)
        self.pass_entry.delete(0, tk.END)
        # 显示登录界面
        self.show_login()


# 程序入口
if __name__ == "__main__":
    root = tk.Tk()  # 创建主窗口
    app = ChatApp(root)  # 创建聊天应用实例
    root.mainloop()  # 启动事件循环
import tkinter as tk
from tkinter import scrolledtext, messagebox, Listbox, Scrollbar, Frame, Label, filedialog, Menu
from PIL import Image, ImageTk
import websocket
import threading
import json
import os
import base64
import io
import requests
import time
from datetime import datetime

class ChatApp:
    def __init__(self, root):
        self.root = root
        self.root.title("聊天室")
        self.root.geometry("1000x650")
        self.root.configure(bg="#f0f0f0")
        self.ws = None
        self.connected = False
        self.logged_in = False
        self.username = ""
        self.avatar = ""
        self.chat_mode = "public"
        self.private_target = None
        self.avatar_dir = "avatars"
        self.init_avatar_env()
        self.avatar_list = self.load_avatars()
        self.selected_idx = 0
        self.emojis = ["😀","😁","😂","😃","😄","😅","😆","😉","😊","😋","😎","😍","😘","🥰","😗","😙","😚","🙂","🤗","🤩","🤔","🤨","😐","😑","😶","🙄","😏","😣","😥","😮","😴","😌","😛","😜","😝","🤤","😒","😓","😔","😕"]
        self.create_login_ui()
        self.create_chat_ui()
        self.show_login()
        self.connect_ws()

    def init_avatar_env(self):
        os.makedirs(self.avatar_dir, exist_ok=True)
        default = os.path.join(self.avatar_dir, "default.png")
        if not os.path.exists(default):
            img = Image.new("RGB", (100, 100), (200, 200, 200))
            img.save(default)

    def load_avatars(self):
        avatars = [f for f in os.listdir(self.avatar_dir) if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif"))]
        return avatars if avatars else ["default.png"]

    def get_avatar_path(self, filename):
        if not filename:
            return os.path.join(self.avatar_dir, "default.png")
        path = os.path.join(self.avatar_dir, filename)
        return path if os.path.exists(path) else os.path.join(self.avatar_dir, "default.png")

    def resize_image(self, path, size):
        try:
            img = Image.open(path)
            img = img.resize(size, Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(img)
        except:
            img = Image.new("RGB", size, (200, 200, 200))
            return ImageTk.PhotoImage(img)

    def create_login_ui(self):
        self.login_frame = Frame(self.root, bg="#f0f0f0", padx=50, pady=30)
        Label(self.login_frame, text="聊天室登录", font=("微软雅黑", 24, "bold"), fg="#2196F3", bg="#f0f0f0").pack(pady=(0, 30))
        panel = Frame(self.login_frame, bg="white", bd=2, relief=tk.GROOVE)
        panel.pack(pady=20)
        left = Frame(panel, bg="white", padx=20, pady=20, width=180, height=250)
        left.grid(row=0, column=0, sticky="ns")
        left.grid_propagate(False)
        Label(left, text="选择头像", font=("微软雅黑", 12), bg="white").pack(pady=(0, 10))
        self.avatar_label = Label(left, bg="white", bd=1, relief=tk.SUNKEN, width=100, height=100)
        self.avatar_label.pack(pady=(0, 15))
        btn_frame = Frame(left, bg="white")
        btn_frame.pack()
        tk.Button(btn_frame, text="◀", command=self.prev_avatar, font=("微软雅黑", 10), width=6).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="▶", command=self.next_avatar, font=("微软雅黑", 10), width=6).pack(side=tk.LEFT, padx=2)
        right = Frame(panel, bg="white", padx=30, pady=30, width=250)
        right.grid(row=0, column=1, sticky="ns")
        right.grid_propagate(False)
        Label(right, text="用户名", font=("微软雅黑", 11), bg="white").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
        self.user_entry = tk.Entry(right, font=("微软雅黑", 11), width=20)
        self.user_entry.grid(row=1, column=0, pady=(0, 15))
        Label(right, text="密码", font=("微软雅黑", 11), bg="white").grid(row=2, column=0, sticky=tk.W, pady=(0, 5))
        self.pass_entry = tk.Entry(right, font=("微软雅黑", 11), width=20, show="*")
        self.pass_entry.grid(row=3, column=0, pady=(0, 20))
        self.login_btn = tk.Button(right, text="登录", command=self.login, font=("微软雅黑", 12, "bold"), bg="#2196F3", fg="white", width=12, height=1, state=tk.DISABLED)
        self.login_btn.grid(row=4, column=0)
        self.status_label = Label(self.login_frame, text="正在连接...", font=("微软雅黑", 10), fg="#FF9800", bg="#f0f0f0")
        self.status_label.pack(pady=10)
        self.update_avatar()

    def prev_avatar(self):
        if self.avatar_list:
            self.selected_idx = (self.selected_idx - 1) % len(self.avatar_list)
            self.update_avatar()

    def next_avatar(self):
        if self.avatar_list:
            self.selected_idx = (self.selected_idx + 1) % len(self.avatar_list)
            self.update_avatar()

    def update_avatar(self):
        if self.avatar_list:
            self.avatar = self.avatar_list[self.selected_idx]
            img = self.resize_image(self.get_avatar_path(self.avatar), (100, 100))
            self.avatar_label.config(image=img)
            self.avatar_label.image = img

    def create_chat_ui(self):
        self.chat_frame = Frame(self.root, bg="#f0f0f0")
        main_paned = tk.PanedWindow(self.chat_frame, orient=tk.HORIZONTAL, sashwidth=6)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        left = Frame(main_paned, bg="white", bd=2, relief=tk.GROOVE, width=180)
        main_paned.add(left)
        self.mode_btn = tk.Button(left, text="群聊", command=self.toggle_mode, font=("微软雅黑", 11), bg="#2196F3", fg="white", width=12, pady=5)
        self.mode_btn.pack(pady=10)
        self.target_label = Label(left, text="", font=("微软雅黑", 10), bg="white", fg="#666")
        self.target_label.pack(pady=(0, 10))
        Label(left, text="在线用户", font=("微软雅黑", 12, "bold"), bg="#4CAF50", fg="white").pack(fill=tk.X, pady=5)
        list_frame = Frame(left, bg="white")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        scroll = Scrollbar(list_frame)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.user_list = Listbox(list_frame, yscrollcommand=scroll.set, font=("微软雅黑", 10), bg="white", bd=0)
        self.user_list.pack(fill=tk.BOTH, expand=True)
        self.user_list.bind("<Button-3>", self.show_context_menu)
        scroll.config(command=self.user_list.yview)
        right = Frame(main_paned, bg="white", bd=2, relief=tk.GROOVE)
        main_paned.add(right, minsize=500)
        user_bar = Frame(right, bg="#2196F3")
        user_bar.pack(fill=tk.X)
        self.my_avatar = Label(user_bar, bg="#2196F3")
        self.my_avatar.pack(side=tk.LEFT, padx=10, pady=8)
        self.user_info = Label(user_bar, text="未登录", font=("微软雅黑", 12, "bold"), fg="white", bg="#2196F3")
        self.user_info.pack(side=tk.LEFT, padx=(0, 10), pady=8)
        chat_frame = Frame(right, bg="white")
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.chat_text = scrolledtext.ScrolledText(chat_frame, wrap=tk.WORD, font=("微软雅黑", 11), bg="#f9f9f9", state=tk.DISABLED)
        self.chat_text.pack(fill=tk.BOTH, expand=True)
        send_frame = Frame(right, bg="white", bd=1, relief=tk.GROOVE)
        send_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        tool_frame = Frame(send_frame, bg="white")
        tool_frame.pack(fill=tk.X, padx=8, pady=(8, 0))
        tk.Button(tool_frame, text="😀 表情", command=self.show_emojis, font=("微软雅黑", 9), width=8).pack(side=tk.LEFT, padx=2)
        tk.Button(tool_frame, text="📷 图片", command=self.select_image, font=("微软雅黑", 9), width=8).pack(side=tk.LEFT, padx=2)
        tk.Button(tool_frame, text="📁 文件", command=self.select_file, font=("微软雅黑", 9), width=8).pack(side=tk.LEFT, padx=2)
        self.msg_input = tk.Text(send_frame, height=3, wrap=tk.WORD, font=("微软雅黑", 11), bd=1, relief=tk.SUNKEN)
        self.msg_input.pack(fill=tk.X, padx=8, pady=8)
        btn_frame = Frame(send_frame, bg="white")
        btn_frame.pack(fill=tk.X, padx=8, pady=(0, 8))
        tk.Button(btn_frame, text="刷新历史", command=self.refresh_history, bg="#FF9800", fg="white", font=("微软雅黑", 10), width=8).pack(side=tk.LEFT, padx=2)
        self.send_btn = tk.Button(btn_frame, text="发送", command=self.send_msg, bg="#4CAF50", fg="white", font=("微软雅黑", 11), width=10)
        self.send_btn.pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="退出", command=self.logout, bg="#F44336", fg="white", font=("微软雅黑", 11), width=10).pack(side=tk.RIGHT)

    def toggle_mode(self):
        self.chat_mode = "private" if self.chat_mode == "public" else "public"
        self.mode_btn.config(text="私聊" if self.chat_mode == "private" else "群聊", bg="#E91E63" if self.chat_mode == "private" else "#2196F3")
        self.target_label.config(text="")
        self.private_target = None
        self.chat_text.config(state=tk.NORMAL)
        self.chat_text.delete(1.0, tk.END)
        self.chat_text.insert(tk.END, f"=== {'私聊' if self.chat_mode == 'private' else '群聊'}模式 ===\n")
        self.chat_text.config(state=tk.DISABLED)

    def show_context_menu(self, event):
        index = self.user_list.nearest(event.y)
        if index < 0:
            return
        item = self.user_list.get(index)
        if not item or item.strip() == "" or "在线用户" in item:
            return
        username = item.strip()
        if "👤" in username:
            username = username.replace("👤", "").strip()
        if "." in username:
            username = username.split(".")[1].strip()
        if username == self.username:
            return
        menu = Menu(self.root, tearoff=0)
        menu.add_command(label=f"与 {username} 私聊", command=lambda: self.start_private(username))
        menu.add_separator()
        menu.add_command(label="取消")
        menu.tk_popup(event.x_root, event.y_root)

    def start_private(self, target):
        self.chat_mode = "private"
        self.private_target = target
        self.mode_btn.config(text="私聊", bg="#E91E63")
        self.target_label.config(text=f"私聊: {target}")
        self.chat_text.config(state=tk.NORMAL)
        self.chat_text.delete(1.0, tk.END)
        self.chat_text.insert(tk.END, f"=== 与 {target} 的私聊 ===\n")
        self.chat_text.config(state=tk.DISABLED)
        self.get_history(target)

    def get_history(self, target):
        if not self.connected or not self.logged_in:
            return
        try:
            self.ws.send(json.dumps({
                "type": "get_history",
                "target_user": target,
                "limit": 50
            }))
        except:
            pass

    def show_emojis(self):
        if hasattr(self, 'emoji_win') and self.emoji_win.winfo_exists():
            self.emoji_win.destroy()
        self.emoji_win = tk.Toplevel(self.root)
        self.emoji_win.title("表情")
        self.emoji_win.geometry("300x250")
        x = self.root.winfo_rootx() + self.msg_input.winfo_x() + 50
        y = self.root.winfo_rooty() + self.msg_input.winfo_y() - 250
        self.emoji_win.geometry(f"+{x}+{y}")
        frame = Frame(self.emoji_win)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        for i, emoji in enumerate(self.emojis[:40]):
            row, col = divmod(i, 8)
            btn = tk.Button(frame, text=emoji, font=("Segoe UI Emoji", 14), command=lambda e=emoji: self.insert_emoji(e), width=3, height=1)
            btn.grid(row=row, column=col, padx=2, pady=2)

    def insert_emoji(self, emoji):
        self.msg_input.insert(tk.INSERT, emoji)
        self.msg_input.focus()
        if hasattr(self, 'emoji_win'):
            self.emoji_win.destroy()

    def select_image(self):
        filepath = filedialog.askopenfilename(
            title="选择图片",
            filetypes=[
                ("图片文件", "*.jpg *.jpeg *.png *.gif *.bmp *.webp"),
                ("所有文件", "*.*")
            ]
        )
        if not filepath:
            return
        try:
            file_size = os.path.getsize(filepath)
            if file_size > 50 * 1024 * 1024:
                if not messagebox.askyesno("提示", f"图片较大({file_size//1024}KB)，是否继续上传？"):
                    return
            self.status_label.config(text="正在上传图片...", fg="#FF9800")
            self.root.update()
            with open(filepath, 'rb') as f:
                files = {'file': (os.path.basename(filepath), f)}
                data = {
                    'username': self.username,
                    'chat_mode': self.chat_mode,
                    'target_user': self.private_target if self.chat_mode == 'private' else ''
                }
                try:
                    response = requests.post("http://127.0.0.1:8000/api/upload_image", files=files, data=data, timeout=30)
                    if response.status_code == 200:
                        result = response.json()
                        if result.get('status') == 'success':
                            self.send_file_message(result['url'], result['filename'], "image")
                            self.status_label.config(text="图片上传成功", fg="#4CAF50")
                        else:
                            messagebox.showerror("上传失败", result.get('message', '未知错误'))
                            self.status_label.config(text="", fg="#f0f0f0")
                    else:
                        messagebox.showerror("上传失败", f"服务器错误: {response.status_code}")
                        self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.ConnectionError:
                    self.send_file_via_websocket(filepath, "image")
                    self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.Timeout:
                    messagebox.showerror("错误", "上传超时")
                    self.status_label.config(text="", fg="#f0f0f0")
        except Exception as e:
            messagebox.showerror("错误", f"处理图片失败: {e}")
            self.status_label.config(text="", fg="#f0f0f0")

    def select_file(self):
        filepath = filedialog.askopenfilename(
            title="选择文件",
            filetypes=[("所有文件", "*.*")]
        )
        if not filepath:
            return
        try:
            file_size = os.path.getsize(filepath)
            if file_size > 50 * 1024 * 1024:
                if not messagebox.askyesno("提示", f"文件较大({file_size//1024}KB)，是否继续上传？"):
                    return
            self.status_label.config(text="正在上传文件...", fg="#FF9800")
            self.root.update()
            with open(filepath, 'rb') as f:
                files = {'file': (os.path.basename(filepath), f)}
                data = {
                    'username': self.username,
                    'chat_mode': self.chat_mode,
                    'target_user': self.private_target if self.chat_mode == 'private' else ''
                }
                try:
                    response = requests.post("http://127.0.0.1:8000/api/upload_file", files=files, data=data, timeout=30)
                    if response.status_code == 200:
                        result = response.json()
                        if result.get('status') == 'success':
                            self.send_file_message(result['url'], result['filename'], "file")
                            self.status_label.config(text="文件上传成功", fg="#4CAF50")
                        else:
                            messagebox.showerror("上传失败", result.get('message', '未知错误'))
                            self.status_label.config(text="", fg="#f0f0f0")
                    else:
                        messagebox.showerror("上传失败", f"服务器错误: {response.status_code}")
                        self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.ConnectionError:
                    self.send_file_via_websocket(filepath, "file")
                    self.status_label.config(text="", fg="#f0f0f0")
                except requests.exceptions.Timeout:
                    messagebox.showerror("错误", "上传超时")
                    self.status_label.config(text="", fg="#f0f0f0")
        except Exception as e:
            messagebox.showerror("错误", f"处理文件失败: {e}")
            self.status_label.config(text="", fg="#f0f0f0")

    def send_file_message(self, file_url, filename, file_type):
        if not self.connected or not self.logged_in:
            messagebox.showwarning("提示", "请先登录")
            return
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
            self.ws.send(json.dumps(req))
            self.display_file("我", file_url, filename, file_type, is_self=True, is_private=(self.chat_mode == "private"))
        except Exception as e:
            messagebox.showerror("错误", f"发送失败: {e}")

    def send_file_via_websocket(self, filepath, file_type):
        try:
            with open(filepath, 'rb') as f:
                file_data = base64.b64encode(f.read()).decode('utf-8')
            filename = os.path.basename(filepath)
            file_ext = os.path.splitext(filename)[1]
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
            self.ws.send(json.dumps(req))
        except Exception as e:
            messagebox.showerror("错误", f"发送文件失败: {e}")

    def show_file(self, file_url, sender, filename):
        try:
            file_window = tk.Toplevel(self.root)
            file_window.title(f"文件 - {filename} (来自: {sender})")
            file_window.geometry("400x200")
            x = self.root.winfo_rootx() + 50
            y = self.root.winfo_rooty() + 50
            file_window.geometry(f"+{x}+{y}")
            info_frame = tk.Frame(file_window)
            info_frame.pack(pady=20)
            tk.Label(info_frame, text=f"文件名: {filename}", font=("微软雅黑", 12)).pack(pady=5)
            tk.Label(info_frame, text=f"发送者: {sender}", font=("微软雅黑", 12)).pack(pady=5)
            tk.Label(info_frame, text="点击下方按钮下载文件", font=("微软雅黑", 10), fg="gray").pack(pady=10)
            tk.Button(file_window, text="下载文件", command=lambda: self.download_file(file_url, filename), font=("微软雅黑", 11), width=15).pack(pady=10)
            tk.Button(file_window, text="关闭", command=file_window.destroy, font=("微软雅黑", 11), width=15).pack()
        except Exception as e:
            messagebox.showerror("错误", f"显示文件失败: {e}")

    def download_file(self, file_url, filename):
        try:
            if file_url.startswith('/uploads/'):
                filepath = file_url[1:]
                if os.path.exists(filepath):
                    import shutil
                    dest_path = filedialog.asksaveasfilename(defaultextension=os.path.splitext(filename)[1], initialfile=filename)
                    if dest_path:
                        shutil.copy2(filepath, dest_path)
                        messagebox.showinfo("成功", f"文件已保存到: {dest_path}")
                else:
                    messagebox.showerror("错误", "文件不存在")
            else:
                messagebox.showerror("错误", "无法下载该文件")
        except Exception as e:
            messagebox.showerror("错误", f"下载失败: {e}")

    def connect_ws(self):
        try:
            self.ws = websocket.WebSocketApp(
                "ws://127.0.0.1:8000/ws/chat",
                on_message=self.on_message,
                on_error=self.on_error,
                on_close=self.on_close,
                on_open=self.on_open
            )
            threading.Thread(target=self.ws.run_forever, daemon=True).start()
        except Exception as e:
            self.status_label.config(text=f"连接失败: {e}", fg="#F44336")

    def on_open(self, ws):
        self.connected = True
        self.status_label.config(text="已连接，可以登录", fg="#4CAF50")
        self.login_btn.config(state=tk.NORMAL)

    def on_close(self, ws, code, msg):
        self.connected = False
        self.logged_in = False
        self.username = ""
        self.status_label.config(text="连接断开", fg="#F44336")
        self.login_btn.config(state=tk.DISABLED)
        self.show_login()

    def on_error(self, ws, error):
        self.status_label.config(text=f"连接错误: {error}", fg="#F44336")
        self.login_btn.config(state=tk.DISABLED)

    def on_message(self, ws, message):
        try:
            data = json.loads(message)
            msg_type = data.get("type", "")
            if msg_type == "online_users":
                self.update_user_list(data.get("data", []))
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
            elif msg_type == "login_response":
                if data.get("status") == "success":
                    self.logged_in = True
                    self.username = data.get("username", "")
                    self.avatar = data.get("avatar", "")
                    self.show_chat()
            elif msg_type == "history_all" or msg_type == "history_public" or msg_type == "history_private":
                self.display_history(data)
            elif msg_type == "recent_contacts":
                pass
            elif msg_type == "error" or msg_type == "warning":
                messagebox.showwarning("提示", data.get("msg", ""))
        except Exception as e:
            print(f"消息处理错误: {e}")

    def update_user_list(self, users):
        def _update():
            self.user_list.delete(0, tk.END)
            if not users:
                self.user_list.insert(tk.END, "  暂无在线用户")
                return
            count = len(users)
            self.user_list.insert(tk.END, f" 在线用户 ({count}人)")
            self.user_list.insert(tk.END, "")
            for i, user in enumerate(users, 1):
                username = user.get("username", f"用户{i}")
                display = f"  {i}. {username}"
                if username == self.username:
                    display += " 👤"
                self.user_list.insert(tk.END, display)
        self.root.after(0, _update)

    def display_msg(self, sender, content, is_self=False, is_private=False, msg_type="text", extra=None):
        def _display():
            self.chat_text.config(state=tk.NORMAL)
            time_str = datetime.now().strftime("%H:%M:%S")
            if is_private:
                prefix = f"{time_str} 【{sender}】[私]: "
            else:
                prefix = f"{time_str} 【{sender}】: "
            self.chat_text.insert(tk.END, prefix + content + "\n")
            self.chat_text.see(tk.END)
            self.chat_text.config(state=tk.DISABLED)
        self.root.after(0, _display)

    def display_file(self, sender, file_url, filename, file_type, is_self=False, is_private=False):
        def _display():
            self.chat_text.config(state=tk.NORMAL)
            time_str = datetime.now().strftime("%H:%M:%S")
            if is_private:
                prefix = f"{time_str} 【{sender}】[私]: "
            else:
                prefix = f"{time_str} 【{sender}】: "
            self.chat_text.insert(tk.END, prefix)
            if file_type == "image":
                display_text = f"[图片: {filename}]"
            else:
                display_text = f"[文件: {filename}]"
            self.chat_text.insert(tk.END, display_text + "\n")
            file_tag = f"file_{int(time.time() * 1000)}"
            start_idx = self.chat_text.index(f"end - 2 lines linestart + {len(prefix)}c")
            end_idx = self.chat_text.index("end - 1 lines")
            self.chat_text.tag_add(file_tag, start_idx, end_idx)
            self.chat_text.tag_config(file_tag, foreground="blue", underline=True)
            self.chat_text.tag_bind(file_tag, "<Button-1>",
                lambda e, url=file_url, sender=sender, filename=filename:
                self.show_file(url, sender, filename) if file_type == "file" else self.show_image(url, sender, filename))
            self.chat_text.see(tk.END)
            self.chat_text.config(state=tk.DISABLED)
        self.root.after(0, _display)

    def show_image(self, image_url, sender, filename):
        try:
            img_window = tk.Toplevel(self.root)
            img_window.title(f"图片 - {filename} (来自: {sender})")
            img_window.geometry("600x500")
            x = self.root.winfo_rootx() + 50
            y = self.root.winfo_rooty() + 50
            img_window.geometry(f"+{x}+{y}")
            if image_url.startswith('/uploads/'):
                filepath = image_url[1:]
                if not os.path.exists(filepath):
                    filepath = os.path.join(os.getcwd(), image_url[1:])
                if os.path.exists(filepath):
                    img = Image.open(filepath)
                else:
                    raise FileNotFoundError(f"图片文件不存在: {image_url}")
            elif image_url.startswith('data:image'):
                image_data = image_url.split(',', 1)[1]
                img_bytes = base64.b64decode(image_data)
                img = Image.open(io.BytesIO(img_bytes))
            else:
                messagebox.showerror("错误", f"不支持的图片URL格式: {image_url}")
                return
            width, height = img.size
            max_width, max_height = 550, 400
            if width > max_width or height > max_height:
                ratio = min(max_width/width, max_height/height)
                new_size = (int(width * ratio), int(height * ratio))
                img = img.resize(new_size, Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            img_label = tk.Label(img_window, image=photo)
            img_label.image = photo
            img_label.pack(pady=10)
            info_frame = tk.Frame(img_window)
            info_frame.pack(pady=10)
            tk.Label(info_frame, text=f"发送者: {sender}", font=("微软雅黑", 10)).pack()
            tk.Label(info_frame, text=f"文件名: {filename}", font=("微软雅黑", 10)).pack()
            tk.Label(info_frame, text=f"尺寸: {width} x {height}", font=("微软雅黑", 10)).pack()
            tk.Button(img_window, text="关闭", command=img_window.destroy, font=("微软雅黑", 11), width=15).pack(pady=10)
        except Exception as e:
            messagebox.showerror("错误", f"显示图片失败: {e}")

    def display_history(self, data):
        history = data.get("history", [])
        msg_type = data.get("type", "")
        if not history:
            return
        self.chat_text.config(state=tk.NORMAL)
        current_content = self.chat_text.get(1.0, "end-1c")
        if "════════════════" in current_content:
            self.chat_text.delete(1.0, tk.END)
        if msg_type == "history_public":
            title = "群聊历史消息"
        elif msg_type == "history_private":
            target = data.get("target_user", "")
            title = f"与 {target} 的私聊历史"
        else:
            title = "历史消息"
        self.chat_text.insert(tk.END, f"════════════════ {title}（共{len(history)}条） ════════════════\n\n")
        for msg in history:
            time_str = self.format_time(msg.get('created_at'))
            sender = msg.get('sender', '')
            receiver = msg.get('receiver', 'public')
            content = msg.get('content', '')
            msg_type_val = msg.get('msg_type', 'text')
            extra = msg.get('extra', {})
            if sender == self.username:
                sender_display = "我"
                is_self = True
            else:
                sender_display = sender
                is_self = False
            is_private = receiver != 'public'
            if is_private:
                if is_self:
                    prefix = f"{time_str} 【我】→【{receiver}】: "
                else:
                    prefix = f"{time_str} 【{sender_display}】[私]: "
            else:
                prefix = f"{time_str} 【{sender_display}】: "
            if msg_type_val in ["image", "file"]:
                self.chat_text.insert(tk.END, prefix)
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
                if msg_type_val == "image":
                    display_text = f"[图片: {filename}]"
                else:
                    display_text = f"[文件: {filename}]"
                self.chat_text.insert(tk.END, display_text + "\n")
                if file_url and file_url.startswith('/uploads/'):
                    file_tag = f"file_hist_{msg.get('id', 'unknown')}"
                    start_idx = self.chat_text.index(f"end - 2 lines linestart + {len(prefix)}c")
                    end_idx = self.chat_text.index("end - 1 lines")
                    self.chat_text.tag_add(file_tag, start_idx, end_idx)
                    self.chat_text.tag_config(file_tag, foreground="blue", underline=True)
                    self.chat_text.tag_bind(file_tag, "<Button-1>",
                        lambda e, url=file_url, sender=sender, filename=filename, msg_type_val=msg_type_val:
                        self.show_file(url, sender, filename) if msg_type_val == "file" else self.show_image(url, sender, filename))
            else:
                self.chat_text.insert(tk.END, prefix + content + "\n")
        self.chat_text.insert(tk.END, f"\n{'═' * 60}\n\n")
        self.chat_text.insert(tk.END, f"════════════════ 历史消息结束，开始新对话 ════════════════\n\n")
        self.chat_text.see(tk.END)
        self.chat_text.config(state=tk.DISABLED)

    def format_time(self, time_value):
        if not time_value:
            return "未知时间"
        if isinstance(time_value, str):
            try:
                if 'T' in time_value:
                    dt = datetime.fromisoformat(time_value.replace('Z', '+00:00'))
                elif len(time_value) >= 19:
                    dt = datetime.strptime(time_value[:19], "%Y-%m-%d %H:%M:%S")
                else:
                    dt = datetime.now()
                return dt.strftime("%H:%M:%S")
            except:
                return time_value[:8] if len(time_value) >= 8 else time_value
        if hasattr(time_value, 'strftime'):
            return time_value.strftime("%H:%M:%S")
        return str(time_value)[:8]

    def show_login(self):
        self.chat_frame.pack_forget()
        self.login_frame.pack(fill=tk.BOTH, expand=True)
        self.user_entry.focus()

    def show_chat(self):
        self.login_frame.pack_forget()
        self.chat_frame.pack(fill=tk.BOTH, expand=True)
        self.user_info.config(text=self.username)
        img = self.resize_image(self.get_avatar_path(self.avatar), (40, 40))
        self.my_avatar.config(image=img)
        self.my_avatar.image = img
        self.msg_input.focus()

    def login(self):
        if not self.connected:
            messagebox.showwarning("提示", "请等待连接成功")
            return
        username = self.user_entry.get().strip()
        password = self.pass_entry.get().strip()
        if not username or not password:
            messagebox.showwarning("提示", "请输入用户名和密码")
            return
        req = {
            "type": "login",
            "username": username,
            "password": password,
            "avatar": self.avatar
        }
        try:
            self.ws.send(json.dumps(req))
            self.status_label.config(text="正在登录...", fg="#FF9800")
        except Exception as e:
            messagebox.showerror("错误", f"登录失败: {e}")

    def send_msg(self):
        if not self.connected or not self.logged_in:
            messagebox.showwarning("提示", "请先登录")
            return
        message = self.msg_input.get("1.0", tk.END).strip()
        if not message:
            return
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
            self.ws.send(json.dumps(req))
            self.msg_input.delete("1.0", tk.END)
        except Exception as e:
            messagebox.showerror("错误", f"发送失败: {e}")

    def refresh_history(self):
        if not self.connected or not self.logged_in:
            messagebox.showwarning("提示", "请先登录")
            return
        try:
            if self.chat_mode == "public":
                target_user = ""
            elif self.chat_mode == "private" and self.private_target:
                target_user = self.private_target
            else:
                messagebox.showwarning("提示", "请先选择私聊对象或切换到群聊模式")
                return
            self.ws.send(json.dumps({
                "type": "get_history",
                "target_user": target_user,
                "limit": 50,
                "offset": 0
            }))
        except Exception as e:
            messagebox.showerror("错误", f"刷新失败: {e}")

    def logout(self):
        if self.connected:
            try:
                self.ws.send(json.dumps({"type": "disconnect"}))
            except:
                pass
        self.logged_in = False
        self.username = ""
        self.user_entry.delete(0, tk.END)
        self.pass_entry.delete(0, tk.END)
        self.show_login()

if __name__ == "__main__":
    root = tk.Tk()
    app = ChatApp(root)
    root.mainloop()
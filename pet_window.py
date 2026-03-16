import tkinter as tk
from tkinter import ttk
import threading
import time
from typing import Tuple, Optional
from PIL import Image, ImageTk
import os


class PetWindow:
    def __init__(self, window_size: int = 128, parent=None):
        self.window_size = window_size
        self.parent = parent
        self.root = None
        self.canvas = None
        self.current_position = (0, 0)
        self.is_running = False
        self.gif_frames = []
        self.current_frame = 0
        self.gif_photo = None
        
        # 创建窗口
        self._create_window()
        
    def _create_window(self):
        if self.parent is None:
            self.root = tk.Toplevel()
        else:
            self.root = tk.Toplevel(self.parent)
            
        self.root.title("桌面宠物")
        
        # 设置窗口属性
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)
        self.root.attributes('-transparentcolor', '#f0f0f0')  # 设置透明色
        
        # 设置窗口大小
        self.root.geometry(f"{self.window_size}x{self.window_size}")
        
        # 创建画布（使用GIF背景色）
        self.canvas = tk.Canvas(
            self.root,
            width=self.window_size,
            height=self.window_size,
            bg='#f0f0f0',
            highlightthickness=0
        )
        self.canvas.pack(fill='both', expand=True)
        
        # 初始位置设置在屏幕中心
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        self.update_position(screen_width // 2, screen_height // 2)
        
        # 加载GIF动画
        self._load_gif()
        
        # 启动GIF动画循环
        self._animate_gif()
    
    def _load_gif(self):
        try:
            # 使用绝对路径
            gif_path = os.path.join(os.path.dirname(__file__), "a black cat jumping with a fish (64x64).gif")
            print(f"GIF路径: {gif_path}")
            print(f"工作目录: {os.getcwd()}")
            
            if os.path.exists(gif_path):
                # 加载GIF文件
                self.gif_image = Image.open(gif_path)
                self.gif_frames = []
                
                # 提取所有帧
                try:
                    while True:
                        self.gif_frames.append(self.gif_image.copy())
                        self.gif_image.seek(len(self.gif_frames))
                except EOFError:
                    pass
                
                # 直接在Canvas上绘制第一帧
                if self.gif_frames:
                    self._show_frame(0)
                    
                print(f"成功加载GIF: {len(self.gif_frames)}帧")
            else:
                print(f"GIF文件不存在: {gif_path}")
        except Exception as e:
            print(f"加载GIF失败: {e}")
    
    def _show_frame(self, frame_index):
        if self.canvas and self.gif_frames:
            frame_index = frame_index % len(self.gif_frames)
            frame = self.gif_frames[frame_index]
            
            # 缩放GIF到窗口大小
            if frame.size != (self.window_size, self.window_size):
                frame = frame.resize((self.window_size, self.window_size), Image.LANCZOS)
            
            # 转换为Tkinter兼容格式
            photo = ImageTk.PhotoImage(frame)
            
            # 删除旧的GIF图像
            self.canvas.delete("gif")
            
            # 直接在Canvas上绘制GIF
            self.canvas.create_image(
                self.window_size // 2,
                self.window_size // 2,
                image=photo,
                tags="gif"
            )
            
            # 保存引用防止垃圾回收
            self.gif_photo = photo
    
    def _animate_gif(self):
        if self.canvas and self.gif_frames:
            self.current_frame += 1
            self._show_frame(self.current_frame)
            print(f"动画帧 {self.current_frame} 已显示")
            # 每100ms更新一帧
            self.root.after(100, self._animate_gif)
        else:
            print("动画循环未启动：Canvas或帧列表为空")
    
    def update_position(self, x: int, y: int):
        # 将窗口中心移动到指定位置
        offset = self.window_size // 2
        new_x = x - offset
        new_y = y - offset
        
        self.root.geometry(f"+{new_x}+{new_y}")
        self.current_position = (x, y)
    
    def set_crosshair_style(self, color: str = "#FF0000", width: int = 3):
        pass  # GIF模式下不需要十字准星样式
    
    def set_window_size(self, size: int):
        self.window_size = size
        self.root.geometry(f"{size}x{size}")
        self.canvas.config(width=size, height=size)
        
        # 重新定位到当前位置
        x, y = self.current_position
        self.update_position(x, y)
    
    def show_info(self, text: str):
        # 在十字准星下方显示信息
        self.canvas.delete("info")
        
        center_x = self.window_size // 2
        self.canvas.create_text(
            center_x, self.window_size - 5,
            text=text,
            fill="black",
            font=("Arial", 8),
            anchor="s",
            tags="info"
        )
    
    def clear_info(self):
        self.canvas.delete("info")
    
    def start(self):
        if not self.is_running:
            self.is_running = True
            # 启动GIF动画循环（优先级更高）
            if self.canvas and self.gif_frames:
                print("启动GIF动画循环")
                self._animate_gif()
            # 启动更新循环
            self._update_loop()
    
    def _update_loop(self):
        if self.is_running:
            try:
                # 检查是否有新的目标位置
                if hasattr(self, 'target_position') and self.target_position is not None:
                    self.update_position(*self.target_position)
                # 每30ms更新一次
                self.root.after(30, self._update_loop)
            except Exception as e:
                print(f"更新循环错误: {e}")
    
    def stop(self):
        self.is_running = False
        try:
            self.root.quit()
        except:
            pass
    
    def is_alive(self) -> bool:
        try:
            return self.is_running and self.root is not None and self.root.winfo_exists()
        except:
            return False
    
    def get_position(self) -> Tuple[int, int]:
        return self.current_position


class PetController:
    def __init__(self, window_size: int = 100, parent=None):
        self.pet_window = PetWindow(window_size, parent)
        self.update_interval = 0.03  # 30ms 更新一次
        self.target_position = None
        self.current_position = None
        self.is_running = False
        
    def start(self):
        if not self.is_running:
            self.is_running = True
            self.pet_window.start()
    
    def update_position(self, x: int, y: int):
        self.target_position = (int(x), int(y))
        # 直接设置到窗口对象，让窗口的更新循环处理
        self.pet_window.target_position = self.target_position
    
    def set_crosshair_style(self, color: str, width: int):
        self.pet_window.set_crosshair_style(color, width)
    
    def show_info(self, text: str):
        self.pet_window.show_info(text)
    
    def clear_info(self):
        self.pet_window.clear_info()
    
    def stop(self):
        self.is_running = False
        self.pet_window.stop()
    
    def is_alive(self) -> bool:
        return self.pet_window.is_alive()
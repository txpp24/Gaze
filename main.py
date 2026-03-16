import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk
import threading
import time
from eye_tracker import EyeTracker
from screen_mapper import ScreenMapper
from pet_window import PetController


class EyeTrackingPetApp:
    def __init__(self):
        # 先创建一个临时的Tk根窗口来获取屏幕尺寸
        temp_root = tk.Tk()
        self.screen_width = temp_root.winfo_screenwidth()
        self.screen_height = temp_root.winfo_screenheight()
        temp_root.destroy()
        
        # 初始化组件
        self.eye_tracker = EyeTracker()
        
        # 初始化屏幕映射器
        self.screen_mapper = ScreenMapper(self.screen_width, self.screen_height)
        
        # 摄像头
        self.cap = None
        self.camera_index = 0
        
        # 控制变量
        self.is_running = False
        self.show_debug = True
        self.frame_count = 0
        self.process_every_n_frames = 3  # 每3帧处理一次以提高性能
        
        # 统计信息
        self.fps = 0
        self.last_time = time.time()
        
        # 创建控制面板（主窗口）
        self.control_window = tk.Tk()
        self.control_window.title("眼球追踪宠物控制面板")
        self.control_window.geometry("400x600")
        
        # 在控制面板中创建宠物窗口
        self.pet_controller = PetController(window_size=128, parent=self.control_window)
        
        # 创建控制面板界面
        self._create_control_panel()
        
    def _create_control_panel(self):
        # 标题
        title_label = tk.Label(
            self.control_window,
            text="眼球追踪桌面宠物",
            font=("Arial", 16, "bold")
        )
        title_label.pack(pady=10)
        
        # 控制按钮框架
        control_frame = ttk.LabelFrame(self.control_window, text="控制")
        control_frame.pack(fill="x", padx=10, pady=5)
        
        # 启动/停止按钮
        self.start_button = ttk.Button(
            control_frame,
            text="启动",
            command=self.toggle_tracking
        )
        self.start_button.pack(fill="x", padx=5, pady=5)
        
        # 校准按钮
        calibrate_frame = ttk.Frame(control_frame)
        calibrate_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Button(calibrate_frame, text="开始校准", command=self.start_calibration).pack(side="left", padx=2)
        ttk.Button(calibrate_frame, text="添加校准点", command=self.add_calibration_point).pack(side="left", padx=2)
        ttk.Button(calibrate_frame, text="完成校准", command=self.finish_calibration).pack(side="left", padx=2)
        
        # 重置校准按钮
        ttk.Button(control_frame, text="重置校准", command=self.reset_calibration).pack(fill="x", padx=5, pady=5)
        
        # 设置框架
        settings_frame = ttk.LabelFrame(self.control_window, text="设置")
        settings_frame.pack(fill="x", padx=10, pady=5)
        
        # 平滑因子
        ttk.Label(settings_frame, text="平滑因子:").pack(anchor="w", padx=5)
        self.smoothing_scale = ttk.Scale(
            settings_frame,
            from_=0.1,
            to=0.99,
            value=0.8,
            command=self._update_smoothing
        )
        self.smoothing_scale.pack(fill="x", padx=5, pady=5)
        
        # 水平灵敏度
        ttk.Label(settings_frame, text="水平灵敏度:").pack(anchor="w", padx=5)
        self.sensitivity_scale = ttk.Scale(
            settings_frame,
            from_=0.5,
            to=5.0,
            value=2.0,
            command=self._update_horizontal_sensitivity
        )
        self.sensitivity_scale.pack(fill="x", padx=5, pady=5)
        
        # 垂直灵敏度
        ttk.Label(settings_frame, text="垂直灵敏度:").pack(anchor="w", padx=5)
        self.vertical_sensitivity_scale = ttk.Scale(
            settings_frame,
            from_=0.5,
            to=10.0,
            value=2.0,
            command=self._update_vertical_sensitivity
        )
        self.vertical_sensitivity_scale.pack(fill="x", padx=5, pady=5)
        
        # 水平偏移
        ttk.Label(settings_frame, text="水平偏移:").pack(anchor="w", padx=5)
        self.horizontal_offset_scale = ttk.Scale(
            settings_frame,
            from_=-0.5,
            to=0.5,
            value=0.0,
            command=self._update_horizontal_offset
        )
        self.horizontal_offset_scale.pack(fill="x", padx=5, pady=5)
        
        # 垂直偏移
        ttk.Label(settings_frame, text="垂直偏移:").pack(anchor="w", padx=5)
        self.vertical_offset_scale = ttk.Scale(
            settings_frame,
            from_=-0.5,
            to=0.5,
            value=0.0,
            command=self._update_vertical_offset
        )
        self.vertical_offset_scale.pack(fill="x", padx=5, pady=5)
        
        # 非线性灵敏度
        self.nonlinear_sensitivity_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            settings_frame,
            text="使用非线性灵敏度（中心高边缘低）",
            variable=self.nonlinear_sensitivity_var,
            command=self._toggle_nonlinear_sensitivity
        ).pack(anchor="w", padx=5, pady=5)
        
        # 宠物大小
        ttk.Label(settings_frame, text="宠物大小:").pack(anchor="w", padx=5)
        self.size_scale = ttk.Scale(
            settings_frame,
            from_=50,
            to=200,
            value=120,
            command=self._update_pet_size
        )
        self.size_scale.pack(fill="x", padx=5, pady=5)
        
        # 十字准星颜色
        color_frame = ttk.Frame(settings_frame)
        color_frame.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(color_frame, text="颜色:").pack(side="left")
        colors = ["#FF0000", "#00FF00", "#0000FF", "#FFFF00", "#FF00FF", "#00FFFF"]
        self.color_var = tk.StringVar(value="#FF0000")
        for color in colors:
            ttk.Radiobutton(
                color_frame,
                text="",
                variable=self.color_var,
                value=color,
                command=lambda c=color: self._update_color(c)
            ).pack(side="left", padx=2)
        
        # 调试信息
        self.debug_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            settings_frame,
            text="显示调试信息",
            variable=self.debug_var,
            command=self._toggle_debug
        ).pack(anchor="w", padx=5, pady=5)
        
        # 状态信息框架
        status_frame = ttk.LabelFrame(self.control_window, text="状态")
        status_frame.pack(fill="x", padx=10, pady=5)
        
        self.status_labels = {}
        for key in ["FPS", "注视位置", "宠物位置", "校准状态"]:
            frame = ttk.Frame(status_frame)
            frame.pack(fill="x", padx=5, pady=2)
            ttk.Label(frame, text=f"{key}:").pack(side="left")
            label = ttk.Label(frame, text="--")
            label.pack(side="right")
            self.status_labels[key] = label
        
        # 说明
        info_text = """
使用说明:
1. 点击'启动'开始眼球追踪
2. 首次使用建议先校准
3. 校准方法: 点击'开始校准' -> 
   注视屏幕不同位置并点击'添加校准点' -> 
   点击'完成校准'
4. 按'Q'键退出程序
        """
        info_label = tk.Label(
            self.control_window,
            text=info_text,
            justify="left",
            fg="gray"
        )
        info_label.pack(padx=10, pady=10)
        
        # 启动宠物窗口
        self.pet_controller.start()
        
    def toggle_tracking(self):
        if self.is_running:
            self.stop_tracking()
        else:
            self.start_tracking()
    
    def start_tracking(self):
        if self.cap is None:
            self.cap = cv2.VideoCapture(self.camera_index)
            if not self.cap.isOpened():
                print("无法打开摄像头")
                return
        
        self.is_running = True
        self.start_button.config(text="停止")
        
        # 启动追踪线程
        self.tracking_thread = threading.Thread(target=self._tracking_loop, daemon=True)
        self.tracking_thread.start()
        
        print("眼球追踪已启动")
    
    def stop_tracking(self):
        self.is_running = False
        self.start_button.config(text="启动")
        
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        
        cv2.destroyAllWindows()
        print("眼球追踪已停止")
    
    def _tracking_loop(self):
        while self.is_running:
            try:
                ret, frame = self.cap.read()
                if not ret:
                    print("无法读取摄像头帧")
                    break
                
                self.frame_count += 1
                
                # 性能优化：每隔几帧处理一次
                if self.frame_count % self.process_every_n_frames == 0:
                    # 处理眼球追踪
                    eye_data = self.eye_tracker.process_frame(frame)
                    
                    if eye_data is not None:
                        # 计算屏幕位置
                        screen_x, screen_y = self.screen_mapper.gaze_to_screen(
                            eye_data['gaze_x'],
                            eye_data['gaze_y']
                        )
                        
                        # 更新宠物位置
                        self.pet_controller.update_position(screen_x, screen_y)
                        
                        # 显示调试信息
                        if self.show_debug:
                            frame = self.eye_tracker.draw_debug_info(frame, eye_data)
                            
                            # 在宠物窗口显示注视方向
                            gaze_info = f"({eye_data['gaze_x']:.2f}, {eye_data['gaze_y']:.2f})"
                            self.pet_controller.show_info(gaze_info)
                        else:
                            self.pet_controller.clear_info()
                        
                        # 更新状态标签
                        self._update_status_labels(eye_data, screen_x, screen_y)
                    
                    # 计算FPS
                    current_time = time.time()
                    if current_time - self.last_time >= 1.0:
                        self.fps = self.frame_count / (current_time - self.last_time)
                        self.frame_count = 0
                        self.last_time = current_time
                
                # 显示调试窗口
                if self.show_debug:
                    cv2.imshow("Eye Tracking Debug", frame)
                    
                    # 检查按键
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('q'):
                        self.stop_tracking()
                        self.control_window.quit()
                        break
                
                time.sleep(0.01)
                
            except Exception as e:
                print(f"追踪循环错误: {e}")
                break
    
    def _update_status_labels(self, eye_data, screen_x, screen_y):
        try:
            self.status_labels["FPS"].config(text=f"{self.fps:.1f}")
            self.status_labels["注视位置"].config(
                text=f"({eye_data['gaze_x']:.3f}, {eye_data['gaze_y']:.3f})"
            )
            self.status_labels["宠物位置"].config(text=f"({screen_x}, {screen_y})")
            
            calib_status = self.screen_mapper.get_calibration_status()
            if calib_status['is_calibrating']:
                status_text = f"校准中 ({calib_status['points_count']}点)"
            else:
                status_text = "已校准" if calib_status['points_count'] >= 4 else "未校准"
            self.status_labels["校准状态"].config(text=status_text)
            
        except Exception as e:
            print(f"更新状态标签错误: {e}")
    
    def start_calibration(self):
        self.screen_mapper.start_calibration()
        print("校准已开始，请注视屏幕不同位置并点击'添加校准点'")
    
    def add_calibration_point(self):
        # 获取当前注视方向
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                eye_data = self.eye_tracker.process_frame(frame)
                if eye_data is not None:
                    # 获取鼠标当前位置作为屏幕位置
                    import pyautogui
                    mouse_x, mouse_y = pyautogui.position()
                    
                    self.screen_mapper.add_calibration_point(
                        eye_data['gaze_x'],
                        eye_data['gaze_y'],
                        mouse_x,
                        mouse_y
                    )
                    
                    print(f"已添加校准点: 注视({eye_data['gaze_x']:.3f}, {eye_data['gaze_y']:.3f}) "
                          f"-> 鼠标({mouse_x}, {mouse_y})")
                else:
                    print("无法检测到眼睛，请确保面部在摄像头视野内")
            else:
                print("无法读取摄像头帧")
        else:
            print("请先启动摄像头")
    
    def finish_calibration(self):
        success = self.screen_mapper.finish_calibration()
        if success:
            print("校准完成！现在宠物应该能更准确地跟随你的视线了。")
    
    def reset_calibration(self):
        self.screen_mapper.reset_calibration()
        print("校准已重置")
    
    def _update_smoothing(self, value):
        self.screen_mapper.set_smoothing(float(value))
    
    def _update_horizontal_sensitivity(self, value):
        self.screen_mapper.set_horizontal_sensitivity(float(value))
    
    def _update_vertical_sensitivity(self, value):
        self.screen_mapper.set_vertical_sensitivity(float(value))
    
    def _update_vertical_offset(self, value):
        self.screen_mapper.set_vertical_offset(float(value))
    
    def _update_horizontal_offset(self, value):
        self.screen_mapper.set_horizontal_offset(float(value))
    
    def _toggle_nonlinear_sensitivity(self):
        self.screen_mapper.set_nonlinear_sensitivity(self.nonlinear_sensitivity_var.get())
    
    def _update_pet_size(self, value):
        self.pet_controller.pet_window.set_window_size(int(float(value)))
    
    def _update_color(self, color):
        self.pet_controller.set_crosshair_style(color, 3)
    
    def _toggle_debug(self):
        self.show_debug = self.debug_var.get()
        if not self.show_debug:
            cv2.destroyAllWindows()
    
    def run(self):
        try:
            # 在主线程中运行控制面板
            self.control_window.mainloop()
        except KeyboardInterrupt:
            print("程序被用户中断")
        finally:
            self.stop_tracking()
            self.pet_controller.stop()


def main():
    print("正在初始化眼球追踪桌面宠物系统...")
    print("请确保:")
    print("1. 摄像头已连接并正常工作")
    print("2. 已安装所需的依赖库 (pip install -r requirements.txt)")
    print("3. 光线充足，面部清晰可见")
    print()
    
    app = EyeTrackingPetApp()
    app.run()


if __name__ == "__main__":
    main()
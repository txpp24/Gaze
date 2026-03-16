import numpy as np
import cv2
from typing import Tuple, Optional, List
import json
import os


class ScreenMapper:
    def __init__(self, screen_width: int, screen_height: int):
        self.screen_width = screen_width
        self.screen_height = screen_height
        
        # 映射参数（通过校准获得）
        self.calibration_data = {
            'min_gaze_x': -0.15,
            'max_gaze_x': 0.15,
            'min_gaze_y': -0.15,
            'max_gaze_y': 0.15,
            'offset_x': 0,
            'offset_y': 0,
            'scale_x': 1.0,
            'scale_y': 1.0
        }
        
        # 垂直方向偏移，用于调整基准位置
        self.vertical_offset = 0.0
        self.horizontal_offset = 0.0  # 水平方向偏移，用于调整基准位置
        
        # 灵敏度参数
        self.horizontal_sensitivity = 2.0  # 水平灵敏度倍数
        self.vertical_sensitivity = 2.0  # 垂直灵敏度倍数
        self.use_nonlinear_sensitivity = True  # 是否使用非线性灵敏度
        
        # 平滑处理参数
        self.smoothing_factor = 0.8
        self.previous_position = None
        
        # 校准状态
        self.is_calibrating = False
        self.calibration_points = []
        
        # 加载保存的校准数据
        self._load_calibration()
    
    def gaze_to_screen(self, gaze_x: float, gaze_y: float) -> Tuple[int, int]:
        if self.previous_position is None:
            self.previous_position = np.array([self.screen_width // 2, self.screen_height // 2])
        
        # 应用非线性灵敏度：越靠近中心灵敏度越高，越远离中心灵敏度越低
        if self.use_nonlinear_sensitivity:
            # 计算距离中心的距离
            distance_from_center = np.sqrt(gaze_x**2 + gaze_y**2)
            
            # 使用衰减函数：距离越大，灵敏度越低
            # 使用指数衰减，最大衰减到0.3倍
            attenuation_factor = np.exp(-distance_from_center * 2.0)
            attenuation_factor = np.clip(attenuation_factor, 0.3, 1.0)
            
            # 应用衰减后的灵敏度
            current_h_sensitivity = self.horizontal_sensitivity * attenuation_factor
            current_v_sensitivity = self.vertical_sensitivity * attenuation_factor
        else:
            current_h_sensitivity = self.horizontal_sensitivity
            current_v_sensitivity = self.vertical_sensitivity
        
        # 应用灵敏度倍数，放大眼球移动
        gaze_x = gaze_x * current_h_sensitivity
        gaze_y = gaze_y * current_v_sensitivity
        
        # 应用水平偏移
        gaze_x = gaze_x + self.horizontal_offset
        
        # 应用垂直偏移
        gaze_y = gaze_y + self.vertical_offset
        
        # 归一化注视方向到 [0, 1]
        normalized_x = (gaze_x - self.calibration_data['min_gaze_x']) / \
                       (self.calibration_data['max_gaze_x'] - self.calibration_data['min_gaze_x'])
        normalized_y = (gaze_y - self.calibration_data['min_gaze_y']) / \
                       (self.calibration_data['max_gaze_y'] - self.calibration_data['min_gaze_y'])
        
        # 限制在 [0, 1] 范围内
        normalized_x = np.clip(normalized_x, 0, 1)
        normalized_y = np.clip(normalized_y, 0, 1)
        
        # 转换为屏幕坐标
        screen_x = int(normalized_x * self.screen_width * self.calibration_data['scale_x'] + 
                      self.calibration_data['offset_x'])
        screen_y = int(normalized_y * self.screen_height * self.calibration_data['scale_y'] + 
                      self.calibration_data['offset_y'])
        
        # 平滑处理
        current_position = np.array([screen_x, screen_y])
        smoothed_position = (self.smoothing_factor * current_position + 
                           (1 - self.smoothing_factor) * self.previous_position)
        
        self.previous_position = smoothed_position
        
        # 边界限制
        margin = 50
        screen_x = int(np.clip(smoothed_position[0], margin, self.screen_width - margin))
        screen_y = int(np.clip(smoothed_position[1], margin, self.screen_height - margin))
        
        return screen_x, screen_y
    
    def start_calibration(self):
        self.is_calibrating = True
        self.calibration_points = []
        print("开始校准...")
    
    def add_calibration_point(self, gaze_x: float, gaze_y: float, screen_x: int, screen_y: int):
        if not self.is_calibrating:
            return
        
        self.calibration_points.append({
            'gaze_x': gaze_x,
            'gaze_y': gaze_y,
            'screen_x': screen_x,
            'screen_y': screen_y
        })
        
        print(f"添加校准点 {len(self.calibration_points)}: "
              f"注视({gaze_x:.3f}, {gaze_y:.3f}) -> 屏幕({screen_x}, {screen_y})")
    
    def finish_calibration(self):
        if len(self.calibration_points) < 4:
            print("校准点不足，至少需要4个点")
            return False
        
        # 计算注视方向的边界
        gaze_x_values = [p['gaze_x'] for p in self.calibration_points]
        gaze_y_values = [p['gaze_y'] for p in self.calibration_points]
        
        self.calibration_data['min_gaze_x'] = min(gaze_x_values)
        self.calibration_data['max_gaze_x'] = max(gaze_x_values)
        self.calibration_data['min_gaze_y'] = min(gaze_y_values)
        self.calibration_data['max_gaze_y'] = max(gaze_y_values)
        
        # 计算偏移和缩放
        screen_x_values = [p['screen_x'] for p in self.calibration_points]
        screen_y_values = [p['screen_y'] for p in self.calibration_points]
        
        # 简单的线性拟合
        x_range = self.calibration_data['max_gaze_x'] - self.calibration_data['min_gaze_x']
        y_range = self.calibration_data['max_gaze_y'] - self.calibration_data['min_gaze_y']
        
        if x_range > 0:
            self.calibration_data['scale_x'] = (max(screen_x_values) - min(screen_x_values)) / \
                                              (self.screen_width * x_range)
        if y_range > 0:
            self.calibration_data['scale_y'] = (max(screen_y_values) - min(screen_y_values)) / \
                                              (self.screen_height * y_range)
        
        self.is_calibrating = False
        self._save_calibration()
        
        print("校准完成！")
        print(f"注视范围: X[{self.calibration_data['min_gaze_x']:.3f}, "
              f"{self.calibration_data['max_gaze_x']:.3f}], "
              f"Y[{self.calibration_data['min_gaze_y']:.3f}, "
              f"{self.calibration_data['max_gaze_y']:.3f}]")
        
        return True
    
    def _save_calibration(self):
        try:
            with open('calibration.json', 'w') as f:
                json.dump(self.calibration_data, f, indent=2)
            print("校准数据已保存")
        except Exception as e:
            print(f"保存校准数据失败: {e}")
    
    def _load_calibration(self):
        try:
            if os.path.exists('calibration.json'):
                with open('calibration.json', 'r') as f:
                    loaded_data = json.load(f)
                    self.calibration_data.update(loaded_data)
                print("校准数据已加载")
        except Exception as e:
            print(f"加载校准数据失败: {e}")
    
    def reset_calibration(self):
        self.calibration_data = {
            'min_gaze_x': -0.15,
            'max_gaze_x': 0.15,
            'min_gaze_y': -0.1,
            'max_gaze_y': 0.1,
            'offset_x': 0,
            'offset_y': 0,
            'scale_x': 1.0,
            'scale_y': 1.0
        }
        self.previous_position = None
        print("校准数据已重置")
    
    def set_smoothing(self, factor: float):
        self.smoothing_factor = np.clip(factor, 0.1, 0.99)
        print(f"平滑因子设置为: {self.smoothing_factor}")
    
    def set_horizontal_sensitivity(self, sensitivity: float):
        self.horizontal_sensitivity = np.clip(sensitivity, 0.5, 5.0)
        print(f"水平灵敏度设置为: {self.horizontal_sensitivity}")
    
    def set_vertical_sensitivity(self, sensitivity: float):
        self.vertical_sensitivity = np.clip(sensitivity, 0.5, 10.0)
        print(f"垂直灵敏度设置为: {self.vertical_sensitivity}")
    
    def set_nonlinear_sensitivity(self, enable: bool):
        self.use_nonlinear_sensitivity = enable
        status = "启用" if enable else "禁用"
        print(f"非线性灵敏度已{status}")
    
    def set_vertical_offset(self, offset: float):
        self.vertical_offset = np.clip(offset, -0.5, 0.5)
        print(f"垂直偏移设置为: {self.vertical_offset}")
    
    def set_horizontal_offset(self, offset: float):
        self.horizontal_offset = np.clip(offset, -0.5, 0.5)
        print(f"水平偏移设置为: {self.horizontal_offset}")
    
    def get_calibration_status(self) -> dict:
        return {
            'is_calibrating': self.is_calibrating,
            'points_count': len(self.calibration_points),
            'calibration_data': self.calibration_data.copy()
        }
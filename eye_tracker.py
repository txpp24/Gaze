import cv2
import mediapipe as mp
import numpy as np
from typing import Tuple, Optional, List


class EyeTracker:
    def __init__(self, max_num_faces=1, refine_landmarks=True):
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=max_num_faces,
            refine_landmarks=refine_landmarks,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # 眼部关键点索引
        self.LEFT_EYE_INDICES = [33, 133, 145, 159, 468]
        self.RIGHT_EYE_INDICES = [362, 263, 374, 386, 473]
        
        # 眼角索引
        self.LEFT_EYE_CORNER = [33, 133]
        self.RIGHT_EYE_CORNER = [362, 263]
        
        # 虹膜中心索引
        self.LEFT_IRIS_CENTER = 468
        self.RIGHT_IRIS_CENTER = 473
        
    def process_frame(self, frame: np.ndarray) -> Optional[dict]:
        if frame is None:
            return None
        
        # 水平翻转帧以修正镜像问题
        frame = cv2.flip(frame, 1)
        
        # 转换颜色空间
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # 处理帧
        results = self.face_mesh.process(rgb_frame)
        
        if results.multi_face_landmarks:
            landmarks = results.multi_face_landmarks[0]
            return self._extract_eye_data(landmarks, frame.shape)
        
        return None
    
    def _extract_eye_data(self, landmarks, frame_shape: Tuple[int, int, int]) -> dict:
        height, width = frame_shape[:2]
        
        # 获取眼部关键点坐标
        left_eye_points = self._get_eye_points(landmarks, self.LEFT_EYE_INDICES, width, height)
        right_eye_points = self._get_eye_points(landmarks, self.RIGHT_EYE_INDICES, width, height)
        
        # 计算眼角位置
        left_corner1 = self._get_point(landmarks, self.LEFT_EYE_CORNER[0], width, height)
        left_corner2 = self._get_point(landmarks, self.LEFT_EYE_CORNER[1], width, height)
        right_corner1 = self._get_point(landmarks, self.RIGHT_EYE_CORNER[0], width, height)
        right_corner2 = self._get_point(landmarks, self.RIGHT_EYE_CORNER[1], width, height)
        
        # 计算虹膜中心
        left_iris = self._get_point(landmarks, self.LEFT_IRIS_CENTER, width, height)
        right_iris = self._get_point(landmarks, self.RIGHT_IRIS_CENTER, width, height)
        
        # 计算眼睛中心
        left_eye_center = (left_corner1 + left_corner2) / 2
        right_eye_center = (right_corner1 + right_corner2) / 2
        
        # 计算眼睛宽度和高度
        left_eye_width = np.linalg.norm(left_corner2 - left_corner1)
        right_eye_width = np.linalg.norm(right_corner2 - right_corner1)
        
        # 计算虹膜相对于眼睛中心的偏移
        left_gaze_x = (left_iris[0] - left_eye_center[0]) / left_eye_width
        left_gaze_y = (left_iris[1] - left_eye_center[1]) / left_eye_width
        
        right_gaze_x = (right_iris[0] - right_eye_center[0]) / right_eye_width
        right_gaze_y = (right_iris[1] - right_eye_center[1]) / right_eye_width
        
        # 双眼平均注视方向
        gaze_x = (left_gaze_x + right_gaze_x) / 2
        gaze_y = (left_gaze_y + right_gaze_y) / 2
        
        return {
            'left_eye_center': left_eye_center,
            'right_eye_center': right_eye_center,
            'left_iris': left_iris,
            'right_iris': right_iris,
            'gaze_x': gaze_x,
            'gaze_y': gaze_y,
            'left_gaze_x': left_gaze_x,
            'left_gaze_y': left_gaze_y,
            'right_gaze_x': right_gaze_x,
            'right_gaze_y': right_gaze_y,
            'left_eye_width': left_eye_width,
            'right_eye_width': right_eye_width
        }
    
    def _get_eye_points(self, landmarks, indices: List[int], width: int, height: int) -> np.ndarray:
        points = []
        for idx in indices:
            point = self._get_point(landmarks, idx, width, height)
            points.append(point)
        return np.array(points)
    
    def _get_point(self, landmarks, idx: int, width: int, height: int) -> np.ndarray:
        landmark = landmarks.landmark[idx]
        return np.array([landmark.x * width, landmark.y * height])
    
    def draw_debug_info(self, frame: np.ndarray, eye_data: dict):
        if eye_data is None:
            return frame
            
        # 绘制左眼关键点
        left_iris = eye_data['left_iris'].astype(int)
        left_eye_center = eye_data['left_eye_center'].astype(int)
        cv2.circle(frame, tuple(left_iris), 3, (0, 255, 0), -1)
        cv2.circle(frame, tuple(left_eye_center), 2, (255, 0, 0), -1)
        
        # 绘制右眼关键点
        right_iris = eye_data['right_iris'].astype(int)
        right_eye_center = eye_data['right_eye_center'].astype(int)
        cv2.circle(frame, tuple(right_iris), 3, (0, 255, 0), -1)
        cv2.circle(frame, tuple(right_eye_center), 2, (255, 0, 0), -1)
        
        # 显示注视方向
        gaze_text = f"Gaze: ({eye_data['gaze_x']:.3f}, {eye_data['gaze_y']:.3f})"
        cv2.putText(frame, gaze_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        return frame
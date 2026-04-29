import os
import numpy as np
from typing import List, Optional
try:
    import onnxruntime as ort
except ImportError:
    ort = None
from models import FramePose

class ActionClassifier:
    """
    动作分类器 (Action Classifier) - 基于 ONNX 模型进行推理。
    该类设计为接收 MediaPipe 提取的骨骼时间序列，并输出最高的动作类别预测。
    """
    def __init__(self, model_path: str = "models/action_classifier.onnx"):
        self.model_path = model_path
        self.session = None
        self.labels = ["深蹲", "硬拉"] # 根据实际训练的类别进行扩充

        if ort:
            # 获取项目根目录，以支持绝对模型路径
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            absolute_model_path = os.path.join(base_dir, self.model_path)
            if os.path.exists(absolute_model_path):
                try:
                    self.session = ort.InferenceSession(absolute_model_path)
                    print(f"成功加载 ONNX 模型: {absolute_model_path}")
                except Exception as e:
                    print(f"加载 ONNX 模型失败: {e}")
            else:
                print(f"ONNX 模型未找到于路径: {absolute_model_path}")
        else:
            print("onnxruntime 未安装。动作分类器将离线运行。")

    def preprocess(self, poses: List[FramePose]) -> np.ndarray:
        """
        将 FramePose 列表预处理为模型期望的输入张量。
        这里我们构建一个简化的 ST-GCN 输入张量示例：[N, C, T, V, M]
        N: 批次大小 (1)
        C: 坐标维度 (通常为3, x, y, score/z)
        T: 时间帧数 (动态)
        V: 节点数量 (MediaPipe 为 33)
        M: 姿势数量 (通常单人视频对应 1)
        
        由于这里是伪代码示例逻辑，真正的处理依据你在 MMAction2 里的训练数据结构来决定。
        这里简单地将数据整合成 numpy 数组，假设模型输入为 [1, 3, T, 33]
        """
        # 提取时间轴
        num_frames = len(poses)
        num_joints = 33
        
        # 初始化张量 C: 3 (x,y,visibility), T: frames, V: joints
        tensor = np.zeros((3, num_frames, num_joints), dtype=np.float32)
        
        for t, pose in enumerate(poses):
            for v_idx, keypoint_name in enumerate(pose.keypoints.keys()):
                kp = pose.keypoints[keypoint_name]
                if v_idx < num_joints: # 最多处理 33 个点
                    tensor[0, t, v_idx] = kp.x
                    tensor[1, t, v_idx] = kp.y
                    tensor[2, t, v_idx] = kp.visibility
        
        # 增加 batch 和 person 维度 -> [1, 3, T, 33, 1] -> 你好 ST-GCN
        tensor = np.expand_dims(tensor, axis=0) # Batch
        tensor = np.expand_dims(tensor, axis=-1) # Person M
        
        return tensor

    def predict(self, poses: List[FramePose]) -> Optional[str]:
        """
        执行推理。如果模型不存在，则返回 None，代表需要调用启发式降级规则。
        """
        if not self.session or not poses:
            return None
            
        try:
            # 1. 预处理数据
            input_tensor = self.preprocess(poses)
            
            # 2. 从会话中运行推理
            input_name = self.session.get_inputs()[0].name
            outputs = self.session.run(None, {input_name: input_tensor})
            
            # 3. 结果提取
            logits = outputs[0][0] # 假设输出形状批次为 [1, num_classes]
            predicted_idx = np.argmax(logits)
            
            # 如果置信度过低可以加一个阈值判断，如果不通过则返回 None
            # confidence = np.max(softmax(logits))
            
            return self.labels[predicted_idx]
            
        except Exception as e:
            print(f"ONNX 模型推理失败: {e}")
            return None
 
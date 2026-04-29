# prepare_dataset.py
# 将你的后端 MediaPipe 坐标序列转换为 MMAction2 支持的 `.pkl` 格式的示例脚本。
# https://github.com/open-mmlab/mmaction2/blob/main/docs/en/user_guides/data_preparation.md#skeleton-based-action-recognition

import os
import json
import pickle
import numpy as np

def convert_to_mmaction2_format(original_data_dir: str, output_pkl_path: str):
    """
    转化 MediaPipe JSON 序列为 MMAction2 动作识别骨架数据集格式。
    
    预期传入的目录结构应该是:
    data/
      ├── squat_001.json
      ├── squat_002.json
      ├── deadlift_001.json
      └── ...
    """
    annotations = []
    
    # 类别映射
    label_map = {
        "squat": 0,
        "deadlift": 1
    }
    
    for filename in os.listdir(original_data_dir):
        if not filename.endswith('.json'):
            continue
            
        filepath = os.path.join(original_data_dir, filename)
        with open(filepath, 'r') as f:
            video_data = json.load(f)
            
        # 根据文件名推断类别 (假设开头就是类别名)
        action_name = filename.split('_')[0].lower()
        if action_name not in label_map:
            continue
            
        label = label_map[action_name]
        
        # 提取关键点。假设视频有 T 帧，每一帧包含 33 个点，每个点有 X, Y 加上置信度 score。
        # MMAction2 的 keypoint: [M, T, V, C]
        # M: 人数(最大2), T: 帧数, V: 关节点数(33), C: xyz座标(3)
        num_frames = len(video_data)
        M, V, C = 1, 33, 3 
        keypoints = np.zeros((M, num_frames, V, C), dtype=np.float32)
        
        for t, frame in enumerate(video_data):
            # 假设 `frame` 中包含关键点列表
            points = frame.get('keypoints', {})
            # 这里需要根据你的前后端点位的序号进行按序存放
            for v_idx, (name, kp) in enumerate(points.items()):
                if v_idx >= 33:
                    break
                keypoints[0, t, v_idx, 0] = kp['x']
                keypoints[0, t, v_idx, 1] = kp['y']
                keypoints[0, t, v_idx, 2] = kp['visibility']  # 作为第三个维度 score

        anno = dict(
            frame_dir=filename.replace('.json', ''),
            label=label,
            img_shape=(1080, 1920), # 填充原视频分辨率，辅助归一化
            original_shape=(1080, 1920),
            total_frames=num_frames,
            keypoint=keypoints
        )
        annotations.append(anno)
        
    # 保存为 PKL
    with open(output_pkl_path, 'wb') as f:
        pickle.dump(annotations, f)
        
    print(f"成功转换了 {len(annotations)} 个视频的坐标。已保存至 {output_pkl_path}。")

if __name__ == '__main__':
    # 这是一个示例用法，需要先有 JSON 坐标文件
    # os.makedirs('./custom_dataset', exist_ok=True)
    # convert_to_mmaction2_format('./raw_json_poses', './custom_dataset/train_data.pkl')
    pass

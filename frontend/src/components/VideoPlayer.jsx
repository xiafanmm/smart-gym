import React, { useRef, useEffect } from 'react';

// 定义特征点之间的连接以绘制线条（不包括人脸节点 < 11）
// MediaPipe 姿态映射（我们在后端将其映射为了小写字符串名称）
const POSE_CONNECTIONS = [
    ['left_shoulder', 'right_shoulder'],
    ['left_shoulder', 'left_elbow'],
    ['left_elbow', 'left_wrist'],
    ['right_shoulder', 'right_elbow'],
    ['right_elbow', 'right_wrist'],
    ['left_shoulder', 'left_hip'],
    ['right_shoulder', 'right_hip'],
    ['left_hip', 'right_hip'],
    ['left_hip', 'left_knee'],
    ['left_knee', 'left_ankle'],
    ['right_hip', 'right_knee'],
    ['right_knee', 'right_ankle'],
    ['left_ankle', 'left_heel'],
    ['left_heel', 'left_foot_index'],
    ['left_ankle', 'left_foot_index'],
    ['right_ankle', 'right_heel'],
    ['right_heel', 'right_foot_index'],
    ['right_ankle', 'right_foot_index']
];

const VideoPlayer = ({ videoUrl, poses }) => {
    const videoRef = useRef(null);
    const canvasRef = useRef(null);

    useEffect(() => {
        let animationFrameId;

        const renderOverlay = () => {
            const video = videoRef.current;
            const canvas = canvasRef.current;
            if (!video || !canvas || !poses || poses.length === 0) {
                animationFrameId = requestAnimationFrame(renderOverlay);
                return;
            }

            const currentTime = video.currentTime;
            const ctx = canvas.getContext('2d');

            // 清空画布
            ctx.clearRect(0, 0, canvas.width, canvas.height);

            // 使画布尺寸匹配视频实际显示尺寸
            if (canvas.width !== video.clientWidth || canvas.height !== video.clientHeight) {
                canvas.width = video.clientWidth;
                canvas.height = video.clientHeight;
            }

            // 在 poses 数组中找到前后两帧，做线性插值
            let frameA = poses[0], frameB = null;
            for (let i = 0; i < poses.length; i++) {
                if (poses[i].timestamp > currentTime) {
                    frameA = poses[i > 0 ? i - 1 : 0];
                    frameB = poses[i];
                    break;
                }
                if (i === poses.length - 1) frameA = poses[i];
            }

            // 计算插值系数 t ∈ [0, 1]
            let interpolatedKeypoints = frameA.keypoints;
            if (frameB) {
                const span = frameB.timestamp - frameA.timestamp;
                const t = span > 0 ? (currentTime - frameA.timestamp) / span : 0;
                const kpA = frameA.keypoints;
                const kpB = frameB.keypoints;
                interpolatedKeypoints = {};
                for (const name of Object.keys(kpA)) {
                    if (kpB[name]) {
                        interpolatedKeypoints[name] = {
                            x: kpA[name].x + (kpB[name].x - kpA[name].x) * t,
                            y: kpA[name].y + (kpB[name].y - kpA[name].y) * t,
                            z: kpA[name].z + (kpB[name].z - kpA[name].z) * t,
                            visibility: kpA[name].visibility + (kpB[name].visibility - kpA[name].visibility) * t,
                        };
                    } else {
                        interpolatedKeypoints[name] = kpA[name];
                    }
                }
            }

            if (interpolatedKeypoints) {
                const keypoints = interpolatedKeypoints;
                const w = canvas.width;
                const h = canvas.height;
                const threshold = 0.70; // 提高阈值以隐藏举重者背后的错误识别 (幻觉)

                // 绘制连接线（骨骼）
                ctx.lineWidth = 3;
                POSE_CONNECTIONS.forEach(([p1, p2]) => {
                    if (keypoints[p1] && keypoints[p2] && keypoints[p1].visibility > threshold && keypoints[p2].visibility > threshold) {
                        // 用颜色区分左右侧，帮助区分重叠的肢体
                        if (p1.includes('left') || p2.includes('left')) {
                            ctx.strokeStyle = '#00ff88'; // 左侧为绿色
                        } else if (p1.includes('right') || p2.includes('right')) {
                            ctx.strokeStyle = '#00bfff'; // 右侧为蓝色
                        } else {
                            ctx.strokeStyle = '#ffffff'; // 中心部位
                        }

                        ctx.beginPath();
                        ctx.moveTo(keypoints[p1].x * w, keypoints[p1].y * h);
                        ctx.lineTo(keypoints[p2].x * w, keypoints[p2].y * h);
                        ctx.stroke();
                    }
                });

                // 绘制连接点（关节）
                Object.values(keypoints).forEach((point) => {
                    if (point.visibility > threshold) {
                        ctx.fillStyle = '#ff0055';
                        ctx.beginPath();
                        ctx.arc(point.x * w, point.y * h, 5, 0, 2 * Math.PI);
                        ctx.fill();
                        ctx.strokeStyle = '#ffffff';
                        ctx.lineWidth = 2;
                        ctx.stroke();
                    }
                });
            }

            animationFrameId = requestAnimationFrame(renderOverlay);
        };

        // 开始连续循环渲染
        renderOverlay();

        return () => {
            cancelAnimationFrame(animationFrameId);
        };
    }, [poses]);

    return (
        <div className="relative rounded-2xl overflow-hidden bg-slate-900 border border-slate-700 shadow-2xl">
            <video
                ref={videoRef}
                src={videoUrl}
                className="w-full h-auto max-h-[60vh] object-contain"
                playsInline
                loop
                controls
                muted
            />
            {/* 画布绝对定位于视频上方。pointer-events-none 允许点击穿透到下方的原生视频控件 */}
            <canvas
                ref={canvasRef}
                className="absolute top-0 left-0 w-full h-full pointer-events-none"
            />
        </div>
    );
};

export default VideoPlayer;

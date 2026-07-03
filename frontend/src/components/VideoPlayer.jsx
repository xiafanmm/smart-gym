import React, { useRef, useEffect, useState, forwardRef, useImperativeHandle } from 'react';
import { Gauge } from 'lucide-react';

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
const PLAYBACK_RATES = [0.5, 1, 1.5, 2];
const OVERLAY_VISIBILITY_THRESHOLD = 0.70;
const COORDINATE_MARGIN = 0.03;
const ACTION_KEYPOINT_FILTERS = {
    卧推: new Set([
        'left_shoulder',
        'right_shoulder',
        'left_elbow',
        'right_elbow',
        'left_wrist',
        'right_wrist',
        'left_hip',
        'right_hip',
    ]),
};

const getVideoContentRect = (video, canvas) => {
    const viewWidth = canvas.width;
    const viewHeight = canvas.height;
    const mediaWidth = video.videoWidth || viewWidth;
    const mediaHeight = video.videoHeight || viewHeight;

    if (!viewWidth || !viewHeight || !mediaWidth || !mediaHeight) {
        return { x: 0, y: 0, width: viewWidth, height: viewHeight };
    }

    const viewRatio = viewWidth / viewHeight;
    const mediaRatio = mediaWidth / mediaHeight;

    if (viewRatio > mediaRatio) {
        const height = viewHeight;
        const width = height * mediaRatio;
        return {
            x: (viewWidth - width) / 2,
            y: 0,
            width,
            height,
        };
    }

    const width = viewWidth;
    const height = width / mediaRatio;
    return {
        x: 0,
        y: (viewHeight - height) / 2,
        width,
        height,
    };
};

const isRenderablePoint = (point, threshold = OVERLAY_VISIBILITY_THRESHOLD) => (
    point
    && Number.isFinite(point.x)
    && Number.isFinite(point.y)
    && Number.isFinite(point.visibility)
    && point.visibility > threshold
    && point.x >= -COORDINATE_MARGIN
    && point.x <= 1 + COORDINATE_MARGIN
    && point.y >= -COORDINATE_MARGIN
    && point.y <= 1 + COORDINATE_MARGIN
);

const projectPointToCanvas = (point, videoRect) => ({
    x: videoRect.x + point.x * videoRect.width,
    y: videoRect.y + point.y * videoRect.height,
});

const waitForScrollToSettle = (element) => new Promise((resolve) => {
    if (!element) {
        resolve();
        return;
    }

    const prefersReducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    element.scrollIntoView({ behavior: prefersReducedMotion ? 'auto' : 'smooth', block: 'center' });

    if (prefersReducedMotion) {
        window.setTimeout(resolve, 0);
        return;
    }

    const start = performance.now();
    const maxWaitMs = 900;
    let lastTop = null;
    let stableFrames = 0;

    const checkPosition = () => {
        const rect = element.getBoundingClientRect();
        const centerOffset = Math.abs(rect.top + rect.height / 2 - window.innerHeight / 2);
        const fullyVisible = rect.top >= 0 && rect.bottom <= window.innerHeight;
        const nearTarget = fullyVisible || centerOffset < Math.min(80, window.innerHeight * 0.08);
        const stable = lastTop !== null && Math.abs(rect.top - lastTop) < 1;

        stableFrames = stable ? stableFrames + 1 : 0;
        lastTop = rect.top;

        if ((nearTarget && stableFrames >= 3) || performance.now() - start > maxWaitMs) {
            resolve();
            return;
        }

        requestAnimationFrame(checkPosition);
    };

    requestAnimationFrame(checkPosition);
});

const VideoPlayer = forwardRef(({ videoUrl, poses, actionType }, ref) => {
    const containerRef = useRef(null);
    const videoRef = useRef(null);
    const canvasRef = useRef(null);
    const [playbackRate, setPlaybackRate] = useState(1);

    useImperativeHandle(ref, () => ({
        scrollIntoView: () => waitForScrollToSettle(containerRef.current),
        seekTo: async (time, { play = false, playbackRate = 1 } = {}) => {
            const seconds = Number(time);
            const video = videoRef.current;
            if (!video || !Number.isFinite(seconds)) return;

            video.pause();
            video.playbackRate = playbackRate;
            video.currentTime = Math.max(0, seconds);
            if (!play) {
                return;
            }

            try {
                await video.play();
            } catch {
                video.pause();
            }
        },
        playMoment: async (time) => {
            const seconds = Number(time);
            const video = videoRef.current;
            if (!video || !Number.isFinite(seconds)) return;

            video.pause();
            applyPlaybackRate(0.5);
            video.currentTime = Math.max(0, seconds);
            await waitForScrollToSettle(containerRef.current);
            video.pause();
        },
    }));

    const applyPlaybackRate = (rate) => {
        const video = videoRef.current;
        if (video) {
            video.playbackRate = rate;
        }
        setPlaybackRate(rate);
    };

    const handlePlaybackRateToggle = () => {
        const currentIndex = PLAYBACK_RATES.findIndex((rate) => rate === playbackRate);
        const nextRate = PLAYBACK_RATES[(currentIndex + 1) % PLAYBACK_RATES.length];
        applyPlaybackRate(nextRate);
    };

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
                const videoRect = getVideoContentRect(video, canvas);
                const keypointFilter = ACTION_KEYPOINT_FILTERS[actionType] || null;
                const shouldDrawPoint = (name) => (
                    (!keypointFilter || keypointFilter.has(name))
                    && isRenderablePoint(keypoints[name])
                );

                // 绘制连接线（骨骼）
                ctx.lineWidth = 3;
                POSE_CONNECTIONS.forEach(([p1, p2]) => {
                    if (shouldDrawPoint(p1) && shouldDrawPoint(p2)) {
                        // 用颜色区分左右侧，帮助区分重叠的肢体
                        if (p1.includes('left') || p2.includes('left')) {
                            ctx.strokeStyle = '#00ff88'; // 左侧为绿色
                        } else if (p1.includes('right') || p2.includes('right')) {
                            ctx.strokeStyle = '#00bfff'; // 右侧为蓝色
                        } else {
                            ctx.strokeStyle = '#ffffff'; // 中心部位
                        }

                        const point1 = projectPointToCanvas(keypoints[p1], videoRect);
                        const point2 = projectPointToCanvas(keypoints[p2], videoRect);
                        ctx.beginPath();
                        ctx.moveTo(point1.x, point1.y);
                        ctx.lineTo(point2.x, point2.y);
                        ctx.stroke();
                    }
                });

                // 绘制连接点（关节）
                Object.entries(keypoints).forEach(([name, point]) => {
                    if (shouldDrawPoint(name)) {
                        const canvasPoint = projectPointToCanvas(point, videoRect);
                        ctx.fillStyle = '#ff0055';
                        ctx.beginPath();
                        ctx.arc(canvasPoint.x, canvasPoint.y, 5, 0, 2 * Math.PI);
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
    }, [poses, actionType]);

    return (
        <div ref={containerRef} className="relative scroll-mt-6 rounded-2xl overflow-hidden bg-slate-900 border border-slate-700 shadow-2xl">
            <video
                ref={videoRef}
                src={videoUrl}
                className="w-full h-auto max-h-[60vh] object-contain"
                playsInline
                loop
                controls
                muted
                onRateChange={(event) => setPlaybackRate(event.currentTarget.playbackRate)}
            />
            <button
                type="button"
                onClick={handlePlaybackRateToggle}
                className="absolute bottom-14 right-3 z-10 inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-600/70 bg-slate-950/80 px-2.5 text-xs font-semibold text-slate-100 shadow-lg backdrop-blur transition-colors hover:border-cyan-400/60 hover:bg-slate-900 focus:outline-none focus:ring-2 focus:ring-cyan-400/60"
                title="切换播放倍速"
                aria-label={`切换播放倍速，当前 ${playbackRate} 倍速`}
            >
                <Gauge size={15} className="text-cyan-300" />
                {playbackRate}x
            </button>
            {/* 画布绝对定位于视频上方。pointer-events-none 允许点击穿透到下方的原生视频控件 */}
            <canvas
                ref={canvasRef}
                className="absolute top-0 left-0 w-full h-full pointer-events-none"
            />
        </div>
    );
});

export default VideoPlayer;

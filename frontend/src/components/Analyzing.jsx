import React, { useEffect, useState } from 'react';
import { Link, useParams, useNavigate, useLocation } from 'react-router-dom';
import { Activity, AlertTriangle, History, Upload } from 'lucide-react';

const Analyzing = () => {
    const { videoId } = useParams();
    const navigate = useNavigate();
    const location = useLocation();
    const [progress, setProgress] = useState(0);
    const [statusText, setStatusText] = useState('Extracting frames...');
    const [failureMessage, setFailureMessage] = useState('');

    useEffect(() => {
        // 轮询后端获取状态
        let intervalId;

        const checkStatus = async () => {
            try {
                const response = await fetch(`/api/process/status/${videoId}`);
                if (!response.ok) return;
                const data = await response.json();

                if (data.status === 'processing') {
                    setProgress(data.progress || 0);
                    if (data.progress > 30) setStatusText('Detecting keypoints...');
                    if (data.progress > 70) setStatusText('Evaluating posture...');
                } else if (data.status === 'completed') {
                    clearInterval(intervalId);
                    navigate(`/dashboard/${videoId}`, { replace: true, state: location.state });
                } else if (data.status === 'failed') {
                    clearInterval(intervalId);
                    setFailureMessage(data.message || '视频分析失败，请检查视频是否可正常播放并重新上传。');
                }
            } catch (err) {
                console.error('Polling error:', err);
            }
        };

        intervalId = setInterval(checkStatus, 1500);
        // 初始检查
        checkStatus();

        return () => clearInterval(intervalId);
    }, [videoId, navigate, location.state]);

    if (failureMessage) {
        return (
            <div className="flex min-h-[60vh] flex-col items-center justify-center gap-6 text-center">
                <div className="flex h-16 w-16 items-center justify-center rounded-2xl border border-red-500/30 bg-red-500/10 text-red-400">
                    <AlertTriangle size={34} />
                </div>

                <div className="max-w-lg">
                    <h2 className="text-2xl font-bold text-slate-100">分析失败</h2>
                    <p className="mt-3 rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm leading-relaxed text-red-200">
                        {failureMessage}
                    </p>
                    <p className="mt-3 text-sm text-slate-500">
                        建议确认视频能正常播放、人物全身入镜、文件没有损坏，然后重新上传。
                    </p>
                </div>

                <div className="flex flex-wrap justify-center gap-3">
                    <Link
                        to="/upload"
                        className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-500"
                    >
                        <Upload size={16} />
                        重新上传
                    </Link>
                    <Link
                        to="/history"
                        className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-semibold text-slate-200 transition-colors hover:border-slate-500 hover:bg-slate-700"
                    >
                        <History size={16} />
                        查看历史
                    </Link>
                </div>
            </div>
        );
    }

    return (
        <div className="flex flex-col items-center justify-center min-h-[60vh] gap-8">
            <div className="relative flex items-center justify-center">
                <div className="absolute inset-0 bg-blue-500/20 blur-xl rounded-full"></div>
                <div className="relative bg-slate-800 p-6 rounded-3xl border border-slate-700 shadow-xl flex items-center justify-center animate-pulse">
                    <Activity size={48} className="text-blue-400" />
                </div>
            </div>

            <div className="text-center w-full max-w-md">
                <h2 className="text-2xl font-bold mb-2">Analyzing Video</h2>
                <p className="text-slate-400 mb-8">{statusText}</p>

                <div className="w-full h-3 bg-slate-800 rounded-full overflow-hidden border border-slate-700">
                    <div
                        className="h-full bg-gradient-to-r from-blue-500 to-indigo-500 transition-all duration-1000 ease-out"
                        style={{ width: `${Math.max(progress, 5)}%` }}
                    />
                </div>
                <p className="text-sm font-medium text-slate-500 mt-3">{Math.round(progress)}% Complete</p>
            </div>
        </div>
    );
};

export default Analyzing;

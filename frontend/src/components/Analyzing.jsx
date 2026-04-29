import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { Activity } from 'lucide-react';

const Analyzing = () => {
    const { videoId } = useParams();
    const navigate = useNavigate();
    const location = useLocation();
    const [progress, setProgress] = useState(0);
    const [statusText, setStatusText] = useState('Extracting frames...');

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
                    alert('Analysis failed');
                    navigate('/');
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

import React, { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { UploadCloud, Video, AlertCircle, Loader2, Zap, CheckCircle2 } from 'lucide-react';
import { getClientId } from '../utils/clientIdentity';

const ACTION_GROUPS = [
    { group: '胸部', actions: [{ value: '卧推', desc: 'Bench Press' }, { value: '俯卧撑', desc: 'Push-up' }] },
    { group: '背部', actions: [{ value: '引体向上', desc: 'Pull-up' }, { value: '划船', desc: 'Row' }, { value: '高位下拉', desc: 'Lat Pulldown' }] },
    { group: '肩部', actions: [{ value: '推肩', desc: 'Overhead Press' }, { value: '侧平举', desc: 'Lateral Raise' }] },
    { group: '手臂', actions: [{ value: '二头弯举', desc: 'Bicep Curl' }] },
    { group: '腿部', actions: [{ value: '深蹲', desc: 'Squat' }, { value: '硬拉', desc: 'Deadlift' }, { value: '弓步蹲', desc: 'Lunge' }] },
    { group: '核心', actions: [{ value: '卷腹', desc: 'Crunch' }, { value: '悬垂举腿', desc: 'Hanging Leg Raise' }] },
];

const MAX_VIDEO_SIZE_BYTES = 50 * 1024 * 1024;
const SUPPORTED_EXTENSIONS = ['mp4', 'mov', 'webm', 'm4v', 'avi', 'mkv'];
const SHOOTING_TIPS = [
    '单人全身入镜，关节不要被器械或他人遮挡',
    '固定机位拍摄，深蹲/硬拉优先选择侧面角度',
    '光线充足，避免宽松衣物遮住肩、髋、膝',
];

const UploadVideo = () => {
    const [dragActive, setDragActive] = useState(false);
    const [file, setFile] = useState(null);
    const [actionType, setActionType] = useState('');
    const [activeGroup, setActiveGroup] = useState('胸部');
    const [error, setError] = useState('');
    const [uploading, setUploading] = useState(false);
    const inputRef = useRef(null);
    const navigate = useNavigate();

    const handleDrag = (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") setDragActive(true);
        else if (e.type === "dragleave") setDragActive(false);
    };

    const handleDrop = (e) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);
        if (e.dataTransfer.files && e.dataTransfer.files[0]) handleFile(e.dataTransfer.files[0]);
    };

    const handleChange = (e) => {
        e.preventDefault();
        if (e.target.files && e.target.files[0]) handleFile(e.target.files[0]);
    };

    const handleFile = (selectedFile) => {
        setError('');
        const ext = selectedFile.name.split('.').pop()?.toLowerCase();

        if (!SUPPORTED_EXTENSIONS.includes(ext)) {
            setError('请上传 MP4、MOV、WebM、M4V、AVI 或 MKV 格式的视频文件。');
            return;
        }

        if (selectedFile.type && !selectedFile.type.startsWith('video/')) {
            setError('请选择有效的视频文件。');
            return;
        }

        if (selectedFile.size > MAX_VIDEO_SIZE_BYTES) {
            setError('视频文件不能超过 50MB，请压缩后重新上传。');
            return;
        }

        setFile(selectedFile);
    };

    const handleSubmit = async () => {
        if (!file || !actionType) return;
        setUploading(true);
        setError('');
        const formData = new FormData();
        formData.append('video', file);
        formData.append('action_type', actionType);
        formData.append('user_id', getClientId());
        try {
            const response = await fetch('/api/upload', { method: 'POST', body: formData });
            if (!response.ok) {
                const errorData = await response.json().catch(() => ({}));
                throw new Error(errorData.detail || 'Upload failed');
            }
            const data = await response.json();
            navigate(`/analyzing/${data.video_id}`, { state: { from: '/upload' } });
        } catch (err) {
            setError(err.message || 'An error occurred during upload.');
            setUploading(false);
        }
    };

    const currentGroupActions = ACTION_GROUPS.find(g => g.group === activeGroup)?.actions || [];

    return (
        <div className="relative min-h-[80vh] flex flex-col items-center justify-center -mt-8 py-12">
            <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-500/10 rounded-full blur-[120px] pointer-events-none" />
            <div className="absolute top-1/3 left-1/3 -translate-x-1/2 w-[400px] h-[400px] bg-cyan-500/10 rounded-full blur-[100px] pointer-events-none" />

            <div className="relative z-10 text-center mb-10 max-w-2xl mx-auto">
                <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-sm font-medium mb-6">
                    <Zap size={16} className="fill-blue-500/50" />
                    AI 智能健身评估引擎
                </div>
                <h2 className="text-4xl md:text-5xl font-extrabold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 via-indigo-400 to-purple-400 mb-6 tracking-tight">
                    练就完美体态
                </h2>
                <p className="text-lg text-slate-400 max-w-xl mx-auto leading-relaxed">
                    上传您的力量训练视频，获取 AI 级的动作矫正和专业反馈。让我们一起突破瓶颈，安全增肌。
                </p>
            </div>

            <div className={`relative z-10 w-full mx-auto transition-all duration-500 ${file ? 'max-w-4xl' : 'max-w-2xl'}`}>
                {!file ? (
                    /* ── 上传区 ── */
                    <div
                        className={`relative overflow-hidden backdrop-blur-xl border-2 border-dashed rounded-[2rem] p-10 md:p-14 text-center transition-all duration-300 ease-out group
                            ${dragActive
                                ? 'border-blue-500 bg-blue-500/10 scale-[1.02] shadow-[0_0_40px_rgba(59,130,246,0.15)]'
                                : 'border-slate-700 bg-slate-800/40 hover:bg-slate-800/60 hover:border-slate-500 hover:shadow-2xl hover:shadow-blue-900/10'
                            }`}
                        onDragEnter={handleDrag}
                        onDragLeave={handleDrag}
                        onDragOver={handleDrag}
                        onDrop={handleDrop}
                    >
                        <input ref={inputRef} type="file" accept="video/*,.mp4,.mov,.webm,.m4v,.avi,.mkv" className="hidden" onChange={handleChange} />
                        <div className="flex flex-col items-center gap-6">
                            <div className="w-24 h-24 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-blue-400 shadow-xl group-hover:scale-110 transition-transform duration-300">
                                <UploadCloud size={44} strokeWidth={1.5} />
                            </div>
                            <div className="space-y-2">
                                <p className="text-xl font-semibold text-slate-200">点击或将视频拖拽至此处</p>
                                <p className="text-sm font-medium text-slate-500">支持格式: MP4, MOV, WebM, M4V, AVI, MKV (最大 50MB)</p>
                            </div>
                            <button
                                onClick={() => inputRef.current?.click()}
                                className="mt-4 px-8 py-3.5 rounded-full bg-slate-100 hover:bg-white text-slate-900 font-bold transition-all hover:scale-105 hover:shadow-[0_0_20px_rgba(255,255,255,0.3)]"
                            >
                                浏览文件
                            </button>
                            <div className="grid w-full max-w-xl gap-2 pt-2 text-left">
                                {SHOOTING_TIPS.map((tip) => (
                                    <div key={tip} className="flex items-start gap-2 text-sm text-slate-400">
                                        <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-blue-400" />
                                        <span>{tip}</span>
                                    </div>
                                ))}
                            </div>
                        </div>
                    </div>
                ) : (
                    /* ── 文件已选：左右两栏布局 ── */
                    <div className="flex flex-col gap-4 items-stretch lg:flex-row">

                        {/* 左栏：文件信息 + 按钮 */}
                        <div className="flex w-full flex-col justify-between backdrop-blur-xl border border-indigo-500/30 bg-indigo-500/5 rounded-[2rem] p-6 shadow-[0_0_30px_rgba(99,102,241,0.1)] lg:w-64 lg:shrink-0 lg:p-8">
                            <div className="flex flex-col items-center gap-4 text-center sm:flex-row sm:text-left lg:flex-col lg:text-center">
                                <div className="w-16 h-16 rounded-2xl bg-indigo-500/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shadow-[0_0_20px_rgba(99,102,241,0.2)]">
                                    <Video size={32} strokeWidth={1.5} />
                                </div>
                                <div className="min-w-0">
                                    <p className="max-w-[240px] truncate text-sm font-semibold text-slate-200 sm:max-w-[360px] lg:max-w-[180px]">{file.name}</p>
                                    <p className="text-xs text-slate-500 mt-0.5">{(file.size / (1024 * 1024)).toFixed(2)} MB</p>
                                </div>

                                {actionType && (
                                    <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-indigo-500/15 border border-indigo-500/30">
                                        <CheckCircle2 size={13} className="text-indigo-400" />
                                        <span className="text-xs font-semibold text-indigo-300">{actionType}</span>
                                    </div>
                                )}
                            </div>

                            <div className="flex flex-col gap-3 mt-6 sm:flex-row lg:flex-col">
                                <button
                                    onClick={handleSubmit}
                                    disabled={uploading || !actionType}
                                    className="w-full py-3 rounded-2xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-bold transition-all shadow-[0_0_20px_rgba(79,70,229,0.4)] hover:shadow-[0_0_30px_rgba(79,70,229,0.6)] flex items-center justify-center gap-2 disabled:opacity-60 disabled:cursor-not-allowed disabled:hover:shadow-none"
                                >
                                    {uploading ? <><Loader2 size={18} className="animate-spin" />上传中...</> : '开始分析'}
                                </button>
                                <button
                                    onClick={() => { setFile(null); setActionType(''); }}
                                    disabled={uploading}
                                    className="w-full py-2.5 rounded-2xl border border-slate-700 hover:border-slate-500 hover:bg-slate-800 text-slate-400 hover:text-slate-200 text-sm font-medium transition-all disabled:opacity-50"
                                >
                                    重新选择
                                </button>
                            </div>
                        </div>

                        {/* 右栏：肌肉群 Tab + 动作网格 */}
                        <div className="flex flex-1 flex-col gap-4 rounded-[2rem] border border-slate-700 bg-slate-800/40 p-5 backdrop-blur sm:p-6">
                            <p className="text-xs font-semibold text-slate-500 uppercase tracking-widest">选择训练动作</p>

                            {/* 肌肉群 Tab */}
                            <div className="flex flex-wrap gap-2">
                                {ACTION_GROUPS.map(g => (
                                    <button
                                        key={g.group}
                                        onClick={() => setActiveGroup(g.group)}
                                        className={`px-4 py-1.5 rounded-full text-sm font-semibold transition-all
                                            ${activeGroup === g.group
                                                ? 'bg-indigo-500/20 border border-indigo-500/50 text-indigo-300'
                                                : 'bg-slate-800 border border-slate-700 text-slate-400 hover:border-slate-500 hover:text-slate-200'
                                            }`}
                                    >
                                        {g.group}
                                    </button>
                                ))}
                            </div>

                            {/* 动作网格 */}
                            <div className="grid grid-cols-1 gap-3 flex-1 content-start sm:grid-cols-2">
                                {currentGroupActions.map(a => (
                                    <button
                                        key={a.value}
                                        onClick={() => setActionType(a.value)}
                                        disabled={uploading}
                                        className={`relative p-4 rounded-2xl border-2 text-left transition-all duration-200 disabled:opacity-50 group/card
                                            ${actionType === a.value
                                                ? 'border-indigo-500 bg-indigo-500/15 shadow-[0_0_20px_rgba(99,102,241,0.25)]'
                                                : 'border-slate-700 bg-slate-800/60 hover:border-slate-500 hover:bg-slate-700/50'
                                            }`}
                                    >
                                        {actionType === a.value && (
                                            <CheckCircle2 size={16} className="absolute top-3 right-3 text-indigo-400" />
                                        )}
                                        <p className={`text-base font-bold ${actionType === a.value ? 'text-indigo-200' : 'text-slate-200'}`}>
                                            {a.value}
                                        </p>
                                        <p className="text-xs text-slate-500 mt-0.5">{a.desc}</p>
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>
                )}

                {error && (
                    <div className="mt-6 p-4 rounded-xl bg-red-500/10 border border-red-500/20 flex items-center gap-3 text-red-400 backdrop-blur-sm">
                        <AlertCircle size={20} />
                        <p className="font-medium">{error}</p>
                    </div>
                )}
            </div>
        </div>
    );
};

export default UploadVideo;

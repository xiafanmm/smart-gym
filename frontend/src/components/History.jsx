import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
    AlertCircle,
    ArrowRight,
    CheckCircle2,
    Clock,
    FileVideo2,
    Loader2,
    RefreshCw,
    Upload,
} from 'lucide-react';
import { getClientId } from '../utils/clientIdentity';

const STATUS_META = {
    completed: {
        label: '已完成',
        className: 'border-green-500/30 bg-green-500/10 text-green-400',
        icon: CheckCircle2,
    },
    processing: {
        label: '分析中',
        className: 'border-blue-500/30 bg-blue-500/10 text-blue-400',
        icon: Clock,
    },
    failed: {
        label: '失败',
        className: 'border-red-500/30 bg-red-500/10 text-red-400',
        icon: AlertCircle,
    },
};

const formatDateTime = (value) => {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    return new Intl.DateTimeFormat('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
    }).format(date);
};

const getActionName = (item) => item.detected_action || item.action_type || '未知动作';

const StatusBadge = ({ status }) => {
    const meta = STATUS_META[status] || STATUS_META.failed;
    const Icon = meta.icon;

    return (
        <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${meta.className}`}>
            <Icon size={13} />
            {meta.label}
        </span>
    );
};

const HistoryRow = ({ item }) => {
    const isCompleted = item.status === 'completed';
    const isProcessing = item.status === 'processing';
    const target = isCompleted ? `/dashboard/${item.video_id}` : `/analyzing/${item.video_id}`;

    return (
        <li className="grid grid-cols-1 gap-4 border-b border-slate-800 px-4 py-4 last:border-b-0 md:grid-cols-[minmax(0,1fr)_120px_130px_110px] md:items-center">
            <div className="min-w-0">
                <div className="flex min-w-0 items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-slate-700 bg-slate-800 text-slate-300">
                        <FileVideo2 size={20} />
                    </div>
                    <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-100">
                            {item.original_filename || `${getActionName(item)} 视频`}
                        </p>
                        <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                            <span>{item.video_id.slice(0, 8)}</span>
                            <span className="h-1 w-1 rounded-full bg-slate-700" />
                            <span>{formatDateTime(item.created_at)}</span>
                            {item.error_message && (
                                <>
                                    <span className="h-1 w-1 rounded-full bg-slate-700" />
                                    <span className="max-w-full truncate text-red-300">{item.error_message}</span>
                                </>
                            )}
                        </p>
                    </div>
                </div>
            </div>

            <div className="text-sm text-slate-300">
                <span className="text-slate-500 md:hidden">动作：</span>
                {getActionName(item)}
            </div>

            <div className="flex items-center gap-3">
                <StatusBadge status={item.status} />
                {isProcessing && (
                    <span className="text-xs text-slate-500">{item.progress || 0}%</span>
                )}
            </div>

            <div className="flex items-center justify-between gap-3 md:justify-end">
                {isCompleted ? (
                    <span className="text-sm font-bold text-yellow-400">{item.score}/100</span>
                ) : (
                    <span className="text-sm text-slate-500">—</span>
                )}

                {(isCompleted || isProcessing) ? (
                    <Link
                        to={target}
                        state={{ from: '/history' }}
                        className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-700 bg-slate-800 text-slate-200 transition-colors hover:border-blue-500/50 hover:bg-blue-500/10 hover:text-blue-300"
                        title={isCompleted ? '查看报告' : '查看进度'}
                    >
                        <ArrowRight size={17} />
                    </Link>
                ) : (
                    <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-800 bg-slate-900 text-slate-700">
                        <ArrowRight size={17} />
                    </span>
                )}
            </div>
        </li>
    );
};

const History = () => {
    const [items, setItems] = useState([]);
    const [loading, setLoading] = useState(true);
    const [refreshing, setRefreshing] = useState(false);
    const [error, setError] = useState('');

    const fetchHistory = useCallback(async ({ silent = false } = {}) => {
        if (silent) setRefreshing(true);
        else setLoading(true);
        setError('');

        try {
            const params = new URLSearchParams({ user_id: getClientId() });
            const response = await fetch(`/api/videos/history?${params.toString()}`);
            if (!response.ok) throw new Error('Failed to load history');
            const data = await response.json();
            setItems(Array.isArray(data.items) ? data.items : []);
        } catch (err) {
            setError(err.message || '历史记录加载失败');
        } finally {
            setLoading(false);
            setRefreshing(false);
        }
    }, []);

    useEffect(() => {
        fetchHistory();
    }, [fetchHistory]);

    return (
        <div className="flex flex-col gap-6 pb-20">
            <div className="flex flex-col gap-4 border-b border-slate-800 pb-6 sm:flex-row sm:items-center sm:justify-between">
                <div>
                    <h2 className="text-2xl font-bold text-slate-100">历史报告</h2>
                    <p className="mt-1 text-sm text-slate-500">共 {items.length} 条分析记录</p>
                </div>

                <div className="flex flex-wrap gap-3">
                    <button
                        onClick={() => fetchHistory({ silent: true })}
                        disabled={loading || refreshing}
                        className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-semibold text-slate-200 transition-colors hover:border-slate-500 hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60 sm:flex-none"
                    >
                        <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
                        刷新
                    </button>
                    <Link
                        to="/upload"
                        className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-500 sm:flex-none"
                    >
                        <Upload size={16} />
                        上传
                    </Link>
                </div>
            </div>

            {error && (
                <div className="rounded-xl border border-red-500/20 bg-red-500/10 p-4 text-sm text-red-300">
                    {error}
                </div>
            )}

            {loading ? (
                <div className="flex min-h-[40vh] flex-col items-center justify-center gap-4 text-slate-400">
                    <Loader2 size={40} className="animate-spin text-blue-400" />
                    <p>加载历史记录...</p>
                </div>
            ) : items.length === 0 ? (
                <div className="flex min-h-[40vh] flex-col items-center justify-center gap-5 rounded-xl border border-slate-800 bg-slate-900/40 px-6 text-center">
                    <div className="flex h-14 w-14 items-center justify-center rounded-xl border border-slate-700 bg-slate-800 text-slate-300">
                        <FileVideo2 size={28} />
                    </div>
                    <div>
                        <p className="font-semibold text-slate-200">暂无历史报告</p>
                        <p className="mt-1 text-sm text-slate-500">上传并完成一次视频分析后，记录会显示在这里。</p>
                    </div>
                    <Link
                        to="/upload"
                        className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-blue-500"
                    >
                        <Upload size={16} />
                        上传视频
                    </Link>
                </div>
            ) : (
                <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-900/50">
                    <div className="hidden grid-cols-[minmax(0,1fr)_120px_130px_110px] border-b border-slate-800 px-4 py-3 text-xs font-semibold uppercase tracking-wider text-slate-500 md:grid">
                        <span>视频</span>
                        <span>动作</span>
                        <span>状态</span>
                        <span className="text-right">评分</span>
                    </div>
                    <ul>
                        {items.map((item) => (
                            <HistoryRow key={item.video_id} item={item} />
                        ))}
                    </ul>
                </div>
            )}
        </div>
    );
};

export default History;

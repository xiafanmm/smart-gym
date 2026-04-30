import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
    Activity,
    AlertCircle,
    ArrowRight,
    Award,
    BarChart3,
    CheckCircle2,
    Clock,
    FileVideo2,
    Loader2,
    Minus,
    RefreshCw,
    Trash2,
    TrendingDown,
    TrendingUp,
    Trophy,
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

const readApiError = async (response, fallback) => {
    try {
        const data = await response.json();
        return data.detail || data.error || fallback;
    } catch {
        return fallback;
    }
};

const getSortableTime = (item) => {
    const timestamp = item.completed_at || item.updated_at || item.created_at;
    const date = new Date(timestamp);
    return Number.isNaN(date.getTime()) ? 0 : date.getTime();
};

const scoreTone = (score) => {
    if (score >= 85) return 'text-green-400';
    if (score >= 70) return 'text-yellow-400';
    return 'text-orange-400';
};

const buildHistoryInsights = (items) => {
    const completed = items
        .filter((item) => item.status === 'completed' && Number.isFinite(Number(item.score)))
        .map((item) => ({ ...item, score: Number(item.score) }));

    if (completed.length === 0) return null;

    const sorted = [...completed].sort((a, b) => getSortableTime(b) - getSortableTime(a));
    const totalScore = completed.reduce((sum, item) => sum + item.score, 0);
    const best = completed.reduce((currentBest, item) => (item.score > currentBest.score ? item : currentBest), completed[0]);
    const actionCounts = completed.reduce((counts, item) => {
        const actionName = getActionName(item);
        counts[actionName] = (counts[actionName] || 0) + 1;
        return counts;
    }, {});

    return {
        completedCount: completed.length,
        averageScore: Math.round(totalScore / completed.length),
        best,
        latest: sorted[0],
        previous: sorted[1],
        trend: sorted.slice(0, 8).reverse(),
        actionCounts: Object.entries(actionCounts).sort((a, b) => b[1] - a[1]),
    };
};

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

const StatCard = ({ icon, label, value, detail, className = 'text-slate-100' }) => {
    const StatIcon = icon;

    return (
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-semibold text-slate-500">{label}</span>
                <StatIcon size={18} className="text-slate-500" />
            </div>
            <div className={`mt-3 text-2xl font-bold leading-none ${className}`}>{value}</div>
            {detail && <div className="mt-2 text-xs text-slate-500">{detail}</div>}
        </div>
    );
};

const ProgressOverview = ({ insights }) => {
    if (!insights) return null;

    const scoreDelta = insights.previous ? insights.latest.score - insights.previous.score : null;
    const DeltaIcon = scoreDelta === null || scoreDelta === 0 ? Minus : scoreDelta > 0 ? TrendingUp : TrendingDown;
    const deltaText = scoreDelta === null ? '暂无对比' : scoreDelta === 0 ? '与上次持平' : `${scoreDelta > 0 ? '+' : ''}${scoreDelta} 较上次`;
    const deltaClass = scoreDelta === null || scoreDelta === 0 ? 'text-slate-300' : scoreDelta > 0 ? 'text-green-400' : 'text-orange-400';

    return (
        <section className="space-y-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <StatCard
                    icon={Activity}
                    label="已完成分析"
                    value={insights.completedCount}
                    detail="仅统计已完成报告"
                />
                <StatCard
                    icon={BarChart3}
                    label="平均评分"
                    value={`${insights.averageScore}/100`}
                    detail="反映近期整体质量"
                    className={scoreTone(insights.averageScore)}
                />
                <StatCard
                    icon={Trophy}
                    label="最好成绩"
                    value={`${insights.best.score}/100`}
                    detail={getActionName(insights.best)}
                    className="text-yellow-400"
                />
                <StatCard
                    icon={DeltaIcon}
                    label="最近变化"
                    value={deltaText}
                    detail={`最新 ${insights.latest.score}/100`}
                    className={deltaClass}
                />
            </div>

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
                <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
                    <div className="flex items-center justify-between gap-3">
                        <h3 className="text-sm font-semibold text-slate-200">最近评分趋势</h3>
                        <span className="text-xs text-slate-500">最近 {insights.trend.length} 次</span>
                    </div>
                    <div className="mt-4 flex h-28 items-end gap-2 rounded-lg border border-slate-800 bg-slate-950/40 px-3 pb-3 pt-4">
                        {insights.trend.map((item) => (
                            <Link
                                key={item.video_id}
                                to={`/dashboard/${item.video_id}`}
                                state={{ from: '/history' }}
                                className="group flex min-w-0 flex-1 flex-col items-center justify-end gap-2"
                                title={`${getActionName(item)} ${item.score}/100`}
                            >
                                <div
                                    className="w-full rounded-t bg-blue-500/70 transition-colors group-hover:bg-blue-400"
                                    style={{ height: `${Math.min(100, Math.max(12, item.score))}%` }}
                                />
                                <span className="text-[10px] font-semibold text-slate-500 group-hover:text-slate-300">
                                    {item.score}
                                </span>
                            </Link>
                        ))}
                    </div>
                </div>

                <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
                    <div className="flex items-center justify-between gap-3">
                        <h3 className="text-sm font-semibold text-slate-200">动作分布</h3>
                        <Award size={16} className="text-slate-500" />
                    </div>
                    <div className="mt-4 space-y-3">
                        {insights.actionCounts.slice(0, 5).map(([actionName, count]) => {
                            const width = Math.max(10, Math.round((count / insights.completedCount) * 100));
                            return (
                                <div key={actionName} className="space-y-1.5">
                                    <div className="flex items-center justify-between gap-3 text-xs">
                                        <span className="truncate font-medium text-slate-300">{actionName}</span>
                                        <span className="shrink-0 text-slate-500">{count} 次</span>
                                    </div>
                                    <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                                        <div className="h-full rounded-full bg-cyan-400" style={{ width: `${width}%` }} />
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            </div>
        </section>
    );
};

const HistoryRow = ({ item, deleting, onDelete }) => {
    const isCompleted = item.status === 'completed';
    const isProcessing = item.status === 'processing';
    const target = isCompleted ? `/dashboard/${item.video_id}` : `/analyzing/${item.video_id}`;

    return (
        <li className={`grid grid-cols-1 gap-4 border-b border-slate-800 px-4 py-4 last:border-b-0 md:grid-cols-[minmax(0,1fr)_120px_130px_150px] md:items-center ${deleting ? 'opacity-60' : ''}`}>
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

                <button
                    type="button"
                    onClick={() => onDelete(item.video_id)}
                    disabled={deleting}
                    className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-700 bg-slate-800 text-slate-400 transition-colors hover:border-red-500/50 hover:bg-red-500/10 hover:text-red-300 disabled:cursor-not-allowed disabled:opacity-50"
                    title="删除历史"
                >
                    {deleting ? <Loader2 size={16} className="animate-spin" /> : <Trash2 size={16} />}
                </button>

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
    const [clearing, setClearing] = useState(false);
    const [deletingIds, setDeletingIds] = useState(() => new Set());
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

    const handleDelete = async (videoId) => {
        if (!window.confirm('删除这条历史记录和对应的本地视频文件？')) return;

        setError('');
        setDeletingIds((current) => {
            const next = new Set(current);
            next.add(videoId);
            return next;
        });

        try {
            const params = new URLSearchParams({ user_id: getClientId() });
            const response = await fetch(`/api/video/${videoId}?${params.toString()}`, {
                method: 'DELETE',
            });
            if (!response.ok) {
                throw new Error(await readApiError(response, '删除历史记录失败'));
            }
            setItems((current) => current.filter((item) => item.video_id !== videoId));
        } catch (err) {
            setError(err.message || '删除历史记录失败');
        } finally {
            setDeletingIds((current) => {
                const next = new Set(current);
                next.delete(videoId);
                return next;
            });
        }
    };

    const handleClearHistory = async () => {
        if (!window.confirm(`清空当前浏览器的 ${items.length} 条历史记录和本地视频文件？`)) return;

        setError('');
        setClearing(true);

        try {
            const params = new URLSearchParams({ user_id: getClientId() });
            const response = await fetch(`/api/videos/history?${params.toString()}`, {
                method: 'DELETE',
            });
            if (!response.ok) {
                throw new Error(await readApiError(response, '清空历史记录失败'));
            }
            setItems([]);
        } catch (err) {
            setError(err.message || '清空历史记录失败');
        } finally {
            setClearing(false);
        }
    };

    const insights = buildHistoryInsights(items);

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
                        disabled={loading || refreshing || clearing}
                        className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-semibold text-slate-200 transition-colors hover:border-slate-500 hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-60 sm:flex-none"
                    >
                        <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
                        刷新
                    </button>
                    {items.length > 0 && (
                        <button
                            type="button"
                            onClick={handleClearHistory}
                            disabled={loading || refreshing || clearing}
                            className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2 text-sm font-semibold text-red-200 transition-colors hover:border-red-400/50 hover:bg-red-500/20 disabled:cursor-not-allowed disabled:opacity-60 sm:flex-none"
                        >
                            {clearing ? <Loader2 size={16} className="animate-spin" /> : <Trash2 size={16} />}
                            清空
                        </button>
                    )}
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

            {!loading && items.length > 0 && <ProgressOverview insights={insights} />}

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
                    <div className="hidden grid-cols-[minmax(0,1fr)_120px_130px_150px] border-b border-slate-800 px-4 py-3 text-xs font-semibold uppercase tracking-wider text-slate-500 md:grid">
                        <span>视频</span>
                        <span>动作</span>
                        <span>状态</span>
                        <span className="text-right">操作</span>
                    </div>
                    <ul>
                        {items.map((item) => (
                            <HistoryRow
                                key={item.video_id}
                                item={item}
                                deleting={deletingIds.has(item.video_id)}
                                onDelete={handleDelete}
                            />
                        ))}
                    </ul>
                </div>
            )}
        </div>
    );
};

export default History;

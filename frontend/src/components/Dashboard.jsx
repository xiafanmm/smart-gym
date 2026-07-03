import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowLeft, Award, Loader2, Bot, CheckCircle2, AlertCircle, Info, Download, Camera } from 'lucide-react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import VideoPlayer from './VideoPlayer';
import AICoachChat from './AICoachChat';
import { downloadMarkdownReport } from '../utils/reportExport';
import { getMetricExplanation } from '../utils/metricExplanations';

const MetricCard = ({ metric }) => {
    const explanation = getMetricExplanation(metric.label);
    const statusColor =
        metric.status === '达标' || metric.status === '正常'
            ? 'text-green-400 border-green-500/30 bg-green-500/10'
            : metric.status === '偏差' || metric.status === '不足'
            ? 'text-orange-400 border-orange-500/30 bg-orange-500/10'
            : 'text-slate-400 border-slate-600/30 bg-slate-700/20';

    const StatusIcon =
        metric.status === '达标' || metric.status === '正常'
            ? CheckCircle2
            : metric.status === '偏差' || metric.status === '不足'
            ? AlertCircle
            : Info;

    return (
        <div className={`rounded-xl border p-3 flex flex-col gap-1 ${statusColor}`}>
            <div className="flex items-center justify-between">
                <span className="text-xs font-medium opacity-80">{metric.label}</span>
                <StatusIcon size={14} />
            </div>
            <div className="text-lg font-bold leading-tight">
                {metric.value}{metric.unit || ''}
            </div>
            {metric.ideal && metric.ideal !== '—' && (
                <div className="text-xs opacity-60">理想: {metric.ideal}</div>
            )}
            {explanation && (
                <div className="mt-2 border-t border-current/10 pt-2 text-xs leading-relaxed opacity-70">
                    {explanation}
                </div>
            )}
        </div>
    );
};

const severityMeta = (severity) => {
    if (severity === 'high') return { label: '高风险', className: 'bg-red-500/20 text-red-300 border-red-500/30' };
    if (severity === 'medium') return { label: '中等缺陷', className: 'bg-yellow-500/20 text-yellow-300 border-yellow-500/30' };
    if (severity === 'low') return { label: '建议', className: 'bg-blue-500/20 text-blue-300 border-blue-500/30' };
    return { label: '参考帧', className: 'bg-slate-700/60 text-slate-300 border-slate-600' };
};

const formatSeconds = (value) => {
    const seconds = Number(value);
    return Number.isFinite(seconds) ? `${seconds.toFixed(1)}s` : '—';
};

const MarkdownText = ({ content, className = '' }) => (
    <div
        className={`prose prose-invert prose-sm max-w-none break-words prose-p:leading-relaxed prose-p:my-2 prose-strong:text-white prose-headings:mb-2 prose-headings:mt-4 prose-ul:my-2 prose-ol:my-2 prose-li:my-1 prose-a:text-blue-400 ${className}`}
        dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(marked.parse(content || '')) }}
    />
);

const VisualEvidencePanel = ({ assessment, evidence, onSeek }) => {
    const hasAssessment = Boolean(assessment && assessment.trim());
    const frames = evidence || [];

    if (!hasAssessment && frames.length === 0) {
        return null;
    }

    return (
        <div className="bg-slate-800/40 border border-slate-700/50 rounded-2xl p-6 backdrop-blur">
            <h3 className="text-base font-semibold mb-4 text-white flex items-center gap-2">
                <Camera size={18} className="text-cyan-300" />
                关键帧视觉点评
            </h3>
            {hasAssessment && (
                <MarkdownText content={assessment} className="mb-5 text-slate-200" />
            )}
            {frames.length > 0 && (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {frames.map((frame) => {
                        const meta = severityMeta(frame.severity);
                        return (
                            <button
                                type="button"
                                key={frame.id || `${frame.time}-${frame.image_url}`}
                                onClick={() => onSeek(frame.time)}
                                className="group overflow-hidden rounded-xl border border-slate-700 bg-slate-900/60 text-left transition-colors hover:border-cyan-500/50 hover:bg-slate-900 focus:outline-none focus:ring-2 focus:ring-cyan-500/60"
                            >
                                <div className="aspect-video w-full overflow-hidden bg-slate-950">
                                    <img
                                        src={frame.image_url}
                                        alt={`关键帧 ${formatSeconds(frame.time)}`}
                                        className="h-full w-full object-cover transition-transform group-hover:scale-[1.02]"
                                        loading="lazy"
                                    />
                                </div>
                                <div className="flex min-h-[112px] flex-col gap-2 p-3">
                                    <div className="flex items-center justify-between gap-2">
                                        <span className="text-sm font-semibold text-cyan-200">{formatSeconds(frame.time)}</span>
                                        <span className={`rounded border px-2 py-0.5 text-[11px] font-semibold ${meta.className}`}>
                                            {meta.label}
                                        </span>
                                    </div>
                                    <p className="line-clamp-2 text-xs leading-relaxed text-slate-300">
                                        {frame.issue || '代表性动作画面'}
                                    </p>
                                    <span className="mt-auto text-xs font-medium text-slate-500 group-hover:text-cyan-300">
                                        查看该时刻
                                    </span>
                                </div>
                            </button>
                        );
                    })}
                </div>
            )}
        </div>
    );
};

const Dashboard = () => {
    const { videoId } = useParams();
    const location = useLocation();
    const navigate = useNavigate();
    const playerRef = useRef(null);
    const [reportData, setReportData] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    useEffect(() => {
        const fetchReport = async () => {
            try {
                const res = await fetch(`/api/video/${videoId}/report`);
                if (!res.ok) throw new Error("Failed to fetch evaluation report");
                const data = await res.json();
                if (data.error) throw new Error(data.error);
                setReportData(data);
            } catch (err) {
                setError(err.message);
            } finally {
                setLoading(false);
            }
        };

        fetchReport();
    }, [videoId]);

    if (loading) {
        return (
            <div className="flex flex-col items-center justify-center min-h-[50vh] gap-4">
                <Loader2 size={48} className="animate-spin text-blue-500" />
                <p className="text-slate-400">Loading your evaluation...</p>
            </div>
        );
    }

    if (error) {
        return (
            <div className="text-center min-h-[50vh] flex items-center justify-center flex-col gap-4">
                <p className="text-red-400 bg-red-500/10 p-4 rounded-xl border border-red-500/20">{error}</p>
                <Link to="/" className="text-blue-400 hover:text-blue-300 underline">Return Upload</Link>
            </div>
        );
    }

    const summaryMetrics = (reportData.metrics || []).filter(m => m.status === '—');
    const keyMetrics = (reportData.metrics || []).filter(m => m.status !== '—');
    const visualEvidence = reportData.visual_evidence || [];
    const handleBack = () => {
        navigate(location.state?.from || '/history');
    };
    const handleExport = () => {
        downloadMarkdownReport({ videoId, reportData });
    };
    const seekVideoTo = (time) => {
        const seconds = Number(time);
        if (!Number.isFinite(seconds)) return;
        playerRef.current?.playMoment(seconds);
    };

    return (
        <div className="flex flex-col gap-8 pb-20 mt-4">
            {/* Header */}
            <div className="flex flex-col gap-4 border-b border-slate-800 pb-6 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex min-w-0 items-center gap-4">
                    <button
                        type="button"
                        onClick={handleBack}
                        className="p-2 border border-slate-700 bg-slate-800/50 hover:bg-slate-700 rounded-full text-slate-300 transition-colors"
                        aria-label="返回上一页"
                    >
                        <ArrowLeft size={20} />
                    </button>
                    <div className="min-w-0">
                        <h2 className="text-xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-slate-400 sm:text-2xl">动作智能评估报告</h2>
                        <p className="text-sm text-slate-500 flex flex-wrap items-center gap-2">
                            <span>视频ID: {videoId.split('-')[0]}</span>
                            {reportData?.detected_action && (
                                <>
                                    <span className="w-1 h-1 rounded-full bg-slate-600"></span>
                                    <span className="px-2 py-0.5 rounded bg-blue-500/20 text-blue-400 text-xs font-medium border border-blue-500/20">
                                        检测到动作类型: {reportData.detected_action}
                                    </span>
                                </>
                            )}
                        </p>
                    </div>
                </div>
                <button
                    type="button"
                    onClick={handleExport}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-semibold text-slate-200 transition-colors hover:border-blue-500/50 hover:bg-blue-500/10 hover:text-blue-300 sm:w-auto"
                >
                    <Download size={16} />
                    导出 Markdown
                </button>
            </div>

            {/* AI Coach Initial Assessment */}
            {reportData.initial_assessment && (
                <div className="bg-gradient-to-br from-blue-900/30 to-indigo-900/20 border border-blue-500/30 rounded-2xl p-6 backdrop-blur">
                    <h3 className="text-base font-semibold mb-3 text-blue-300 flex items-center gap-2">
                        <Bot size={18} className="text-blue-400" />
                        AI 教练点评
                    </h3>
                    <MarkdownText content={reportData.initial_assessment} className="text-slate-200" />
                </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                <div className="lg:col-span-2 space-y-6">
                    <VideoPlayer
                        ref={playerRef}
                        videoUrl={reportData.video_url}
                        poses={reportData.poses}
                        actionType={reportData.detected_action}
                    />

                    <VisualEvidencePanel
                        assessment={reportData.visual_assessment}
                        evidence={visualEvidence}
                        onSeek={seekVideoTo}
                    />

                    {/* Score + summary metrics */}
                    <div className="bg-slate-800/40 border border-slate-700/50 rounded-2xl p-6 backdrop-blur">
                        <h3 className="text-lg font-semibold mb-3 text-white flex items-center gap-2">
                            <Award className="text-yellow-400" />
                            综合评分
                            <span className="ml-auto text-3xl font-bold text-yellow-400">{reportData.score}</span>
                            <span className="text-slate-500 text-base font-normal">/100</span>
                        </h3>
                        {summaryMetrics.length > 0 && (
                            <div className="flex gap-4 mt-2">
                                {summaryMetrics.map((m, i) => (
                                    <div key={i} className="text-sm text-slate-400">
                                        <span className="text-slate-300 font-medium">{m.label}：</span>
                                        {m.value}{m.unit || ''}
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    {/* Key metrics grid */}
                    {keyMetrics.length > 0 && (
                        <div className="bg-slate-800/40 border border-slate-700/50 rounded-2xl p-6 backdrop-blur">
                            <h3 className="text-base font-semibold mb-4 text-white">关键指标</h3>
                            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                                {keyMetrics.map((m, i) => (
                                    <MetricCard key={i} metric={m} />
                                ))}
                            </div>
                        </div>
                    )}
                </div>

                {/* Issues panel */}
                <div className="lg:col-span-1 space-y-6">
                    <div className="bg-slate-800/40 border border-slate-700/50 rounded-2xl p-6 h-full min-h-[400px]">
                        <h3 className="text-lg font-semibold mb-4 text-white border-b border-slate-700 pb-3">动作缺陷诊断</h3>
                        {reportData.issues && reportData.issues.length > 0 ? (
                            <ul className="space-y-4">
                                {reportData.issues.map((issue, idx) => (
                                    <li key={idx} className="bg-slate-900/50 border border-slate-700 rounded-xl p-4 flex flex-col gap-2 transition-colors hover:border-slate-600">
                                        <div className="flex items-center justify-between">
                                            <span className={`text-xs font-bold px-2 py-1 rounded w-fit ${issue.severity === 'high' ? 'bg-red-500/20 text-red-400' :
                                                issue.severity === 'medium' ? 'bg-yellow-500/20 text-yellow-400' :
                                                    'bg-blue-500/20 text-blue-400'
                                                }`}>
                                                {issue.severity === 'high' ? '高风险' : issue.severity === 'medium' ? '中等缺陷' : '建议'}
                                            </span>
                                            <button
                                                type="button"
                                                onClick={() => seekVideoTo(issue.time)}
                                                className="text-xs bg-slate-700 hover:bg-slate-600 text-slate-300 px-2 py-1 rounded transition-colors"
                                            >
                                                查看 {formatSeconds(issue.time)}
                                            </button>
                                        </div>
                                        <p className="text-sm text-slate-300 mt-1">{issue.issue}</p>
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <div className="text-center py-12 text-slate-500">
                                <p>动作堪称教科书！</p>
                                <p className="text-sm mt-2">未检测出明显的关键点位错乱异常。</p>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            <AICoachChat videoId={videoId} />
        </div>
    );
};

export default Dashboard;

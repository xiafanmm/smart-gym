import React, { useCallback, useEffect, useState } from 'react';
import { Loader2, Server, WifiOff } from 'lucide-react';

const CHECK_INTERVAL_MS = 15000;
const HEALTH_TIMEOUT_MS = 2500;

const STATUS_META = {
    checking: {
        label: '检查中',
        title: '正在检查后端连接',
        className: 'border-slate-700 bg-slate-800 text-slate-300',
        icon: Loader2,
        iconClassName: 'animate-spin',
    },
    online: {
        label: '后端在线',
        title: '后端 API 正常响应',
        className: 'border-green-500/30 bg-green-500/10 text-green-300',
        icon: Server,
        iconClassName: '',
    },
    offline: {
        label: '后端离线',
        title: '后端 API 无法连接，点击重试',
        className: 'border-red-500/30 bg-red-500/10 text-red-300',
        icon: WifiOff,
        iconClassName: '',
    },
};

const BackendStatus = () => {
    const [status, setStatus] = useState('checking');

    const checkBackend = useCallback(async () => {
        setStatus('checking');
        const controller = new AbortController();
        const timeoutId = window.setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS);

        try {
            const response = await fetch('/api/health', {
                cache: 'no-store',
                signal: controller.signal,
            });
            if (!response.ok) throw new Error('Health check failed');
            const data = await response.json();
            setStatus(data.status === 'ok' ? 'online' : 'offline');
        } catch {
            setStatus('offline');
        } finally {
            window.clearTimeout(timeoutId);
        }
    }, []);

    useEffect(() => {
        checkBackend();
        const intervalId = window.setInterval(checkBackend, CHECK_INTERVAL_MS);
        return () => window.clearInterval(intervalId);
    }, [checkBackend]);

    const meta = STATUS_META[status] || STATUS_META.offline;
    const Icon = meta.icon;

    return (
        <button
            type="button"
            onClick={checkBackend}
            className={`inline-flex h-9 items-center justify-center gap-2 rounded-lg border px-2.5 text-xs font-semibold transition-colors hover:border-slate-500 sm:px-3 ${meta.className}`}
            title={meta.title}
            aria-label={meta.title}
        >
            <Icon size={15} className={meta.iconClassName} />
            <span className="hidden sm:inline">{meta.label}</span>
        </button>
    );
};

export default BackendStatus;

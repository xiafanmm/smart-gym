import React, { useState, useRef, useEffect, Fragment } from 'react';
import { Send, Bot, User, Loader2, X, MessageSquare } from 'lucide-react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
const AICoachChat = ({ videoId }) => {
    const [isOpen, setIsOpen] = useState(false);
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const messagesEndRef = useRef(null);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages, isOpen]);

    // 首次打开时的初始问候
    useEffect(() => {
        if (isOpen && messages.length === 0) {
            handleSend("你好！请结合我刚刚上传的视频评分报告，给我一点动作改进的建议吧！", true);
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isOpen]);

    const handleSend = async (overrideText = null, isInitial = false) => {
        const textToSend = overrideText || input;
        if (!textToSend.trim()) return;

        const userMsg = { role: 'user', content: textToSend };
        setMessages(prev => [...prev, userMsg]);
        setInput('');
        setIsLoading(true);

        try {
            // 我们传递迄今为止的对话历史记录
            const chatHistory = isInitial ? [userMsg] : [...messages, userMsg];

            const response = await fetch(`/api/video/${videoId}/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ chat_history: chatHistory })
            });

            if (!response.ok) throw new Error('Failed to fetch response');

            const data = await response.json();
            setMessages(prev => [...prev, { role: 'assistant', content: data.reply }]);
        } catch (error) {
            setMessages(prev => [...prev, { role: 'assistant', content: `[网络异常] 教练稍微走神了，请稍后再试: ${error.message}` }]);
        } finally {
            setIsLoading(false);
        }
    };

    return (
        <>
            {/* 悬浮操作按钮 (FAB) */}
            {!isOpen && (
                <button
                    onClick={() => setIsOpen(true)}
                    className="fixed bottom-8 right-8 bg-blue-600 hover:bg-blue-500 text-white p-4 rounded-full shadow-2xl hover:scale-110 transition-all z-50 group flex items-center justify-center"
                >
                    <MessageSquare size={28} />
                    <span className="absolute -top-12 bg-slate-800 text-white text-xs px-3 py-1.5 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap border border-slate-700 pointer-events-none">
                        召唤 AI 教练
                    </span>
                    <span className="absolute top-0 right-0 w-3 h-3 bg-red-500 rounded-full animate-pulse border-2 border-slate-900"></span>
                </button>
            )}

            {/* 侧滑面板 */}
            <div className={`fixed inset-y-0 right-0 w-full md:w-[450px] bg-slate-900 border-l border-slate-800 shadow-3xl transform transition-transform duration-300 ease-in-out z-50 flex flex-col ${isOpen ? 'translate-x-0' : 'translate-x-full'}`}>
                {/* 头部 */}
                <div className="flex items-center justify-between px-6 py-4 bg-slate-800/80 border-b border-slate-700 backdrop-blur-md">
                    <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center p-0.5 shadow-lg">
                            <div className="w-full h-full bg-slate-900 rounded-full flex items-center justify-center">
                                <Bot size={22} className="text-blue-400" />
                            </div>
                        </div>
                        <div>
                            <h3 className="font-bold text-slate-100">Qwen AI 教练</h3>
                            <p className="text-xs text-green-400 flex items-center gap-1">
                                <span className="w-1.5 h-1.5 rounded-full bg-green-400"></span> 在线
                            </p>
                        </div>
                    </div>
                    <button
                        onClick={() => setIsOpen(false)}
                        className="text-slate-400 hover:text-white p-2 hover:bg-slate-700 rounded-full transition-colors"
                    >
                        <X size={24} />
                    </button>
                </div>

                {/* 聊天记录区 */}
                <div className="flex-1 overflow-y-auto p-4 space-y-4 scroll-smooth">
                    {messages.map((msg, idx) => (
                        <div key={idx} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                            <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${msg.role === 'user' ? 'bg-slate-700' : 'bg-blue-600/20 text-blue-400 border border-blue-500/30'}`}>
                                {msg.role === 'user' ? <User size={16} className="text-slate-300" /> : <Bot size={16} />}
                            </div>
                            <div className={`max-w-[85%] rounded-2xl px-4 py-3 ${msg.role === 'user'
                                ? 'bg-blue-600 text-white rounded-tr-sm'
                                : 'bg-slate-800 text-slate-200 border border-slate-700 rounded-tl-sm'
                                }`}>
                                {msg.role === 'user' ? (
                                    <div className="whitespace-pre-wrap">{msg.content}</div>
                                ) : (
                                    <div
                                        className="prose prose-invert prose-sm prose-p:leading-relaxed prose-pre:bg-slate-900 prose-a:text-blue-400 max-w-none break-words"
                                        dangerouslySetInnerHTML={{ __html: DOMPurify.sanitize(marked.parse(msg.content)) }}
                                    />
                                )}
                            </div>
                        </div>
                    ))}

                    {isLoading && (
                        <div className="flex gap-3">
                            <div className="flex-shrink-0 w-8 h-8 rounded-full bg-blue-600/20 text-blue-400 border border-blue-500/30 flex items-center justify-center">
                                <Bot size={16} />
                            </div>
                            <div className="max-w-[75%] rounded-2xl px-4 py-3 bg-slate-800 border border-slate-700 rounded-tl-sm text-slate-400 flex items-center gap-2">
                                <Loader2 size={16} className="animate-spin text-blue-500" /> 教练正在打字...
                            </div>
                        </div>
                    )}
                    <div ref={messagesEndRef} />
                </div>

                {/* 输入区 */}
                <div className="p-4 bg-slate-800/50 border-t border-slate-700">
                    <div className="flex items-end gap-2 bg-slate-900 rounded-2xl p-2 border border-slate-700 focus-within:border-blue-500 focus-within:ring-1 focus-within:ring-blue-500 transition-all">
                        <textarea
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyDown={(e) => {
                                if (e.key === 'Enter' && !e.shiftKey) {
                                    e.preventDefault();
                                    handleSend();
                                }
                            }}
                            placeholder="询问教练关于动作或发力的问题..."
                            className="flex-1 bg-transparent border-none text-slate-200 resize-none max-h-32 min-h-[44px] py-3 px-3 focus:ring-0 text-sm"
                            rows={1}
                        />
                        <button
                            onClick={() => handleSend()}
                            disabled={!input.trim() || isLoading}
                            className="bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:hover:bg-blue-600 text-white p-3 rounded-xl transition-colors mb-0.5 mr-0.5"
                        >
                            <Send size={18} />
                        </button>
                    </div>
                    <div className="text-center mt-2">
                        <span className="text-[10px] text-slate-500">Powered by 阿里云通义千问</span>
                    </div>
                </div>
            </div>

            {/* 移动端背景遮罩 */}
            {isOpen && (
                <div
                    className="fixed inset-0 bg-black/50 z-40 md:hidden backdrop-blur-sm"
                    onClick={() => setIsOpen(false)}
                />
            )}
        </>
    );
};

export default AICoachChat;

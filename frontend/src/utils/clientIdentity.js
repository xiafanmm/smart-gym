const STORAGE_KEY = 'smart_gym_client_id';

const createClientId = () => {
    if (globalThis.crypto?.randomUUID) {
        return globalThis.crypto.randomUUID();
    }
    return `client-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
};

export const getClientId = () => {
    try {
        const existing = localStorage.getItem(STORAGE_KEY);
        if (existing) return existing;

        const clientId = createClientId();
        localStorage.setItem(STORAGE_KEY, clientId);
        return clientId;
    } catch {
        return 'anonymous';
    }
};

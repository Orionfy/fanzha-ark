(function (root, factory) {
    const create = factory();
    if (typeof module === 'object' && module.exports) module.exports = create;
    else {
        let storage;
        try { storage = root.localStorage; } catch (_) {}
        root.ArkProgress = create(storage);
    }
})(typeof globalThis === 'object' ? globalThis : this, function () {
    'use strict';
    const key = 'fanzha-ark.local-practice.v1';
    const activities = Object.freeze({
        theater: '闯关剧场', battle: '话术实战营',
        soup: '反诈海龟汤', knowledge: '知识库自测'
    });
    const moduleIds = ['theater', 'battle', 'soup', 'knowledge'];
    function scoreValid(a, b) {
        return Number.isInteger(b) && Number.isInteger(a) && b > 0 && a >= 0 && a <= b;
    }
    function create(storage) {
        function readStored() {
            try {
                const data = JSON.parse(storage.getItem(key));
                if (!data || !Array.isArray(data.events)) return [];
                return data.events.filter(e => e && (e.kind === 'assessment' || Object.hasOwn(activities, e.kind)) && typeof e.id === 'string' && Number.isFinite(e.at)).slice(-500);
            } catch (_) { return []; }
        }
        function record(kind, id, score) {
            if (!Object.hasOwn(activities, kind) || typeof id !== 'string' || !id) return false;
            // Existing historical assessment entries are never rendered or rewritten.
            // Preserve untouched stored legacy records with separate raw reading.
            const events = readStored();
            if (events.some(e => e && e.kind === kind && e.id === id)) return true;
            const event = {kind, id, at: Date.now()};
            if (score && scoreValid(score.correct, score.total)) {
                event.correct = score.correct;
                event.total = score.total;
            }
            try {
                storage.setItem(key, JSON.stringify({events: [...events, event].slice(-500)}));
                return true;
            } catch (_) { return false; }
        }
        function summary() {
            const trainings = readStored().filter(e => moduleIds.includes(e.kind));
            const graded = trainings.filter(e => e.kind === 'knowledge' && scoreValid(e.correct, e.total));
            const denom = graded.reduce((a, e) => a + e.total, 0);
            const correct = graded.reduce((a,e) => a + e.correct, 0);
            return {
                trainings: trainings.length,
                coverage: moduleIds.filter(id => trainings.some(e => e.kind === id)).length,
                accuracy: denom ? Math.round(correct * 100 / denom) : null,
                gradedQuestions: denom,
                recent: trainings.slice().reverse().slice(0,5)
            };
        }
        function clear() {
            try { storage.removeItem(key); return true; } catch (_) { return false; }
        }
        function sessionId() {
            if (globalThis.crypto && typeof globalThis.crypto.randomUUID === 'function') return globalThis.crypto.randomUUID();
            return Date.now().toString(36) + '-' + Math.random().toString(36).slice(2);
        }
        return {record, summary, activities, clear, sessionId};
    }
    return create;
});

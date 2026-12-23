(function () {
    'use strict';

    const HEALTH_ENDPOINT = '/api/status';
    const FALLBACK_HEALTH_ENDPOINT = '/health';
    const POLL_INTERVAL_MS = 1500;
    const MAX_ATTEMPTS = 45;
    const REQUEST_TIMEOUT_MS = 6000;
    const KEEPALIVE_INTERVAL_MS = 240000; // 4 minutes while tab is active

    let lastPingTs = Date.now();
    let keepAliveStarted = false;

    function getSafeNextUrl(raw) {
        if (!raw || typeof raw !== 'string') return null;
        const trimmed = raw.trim();
        if (!trimmed.startsWith('/') || trimmed.startsWith('//') || trimmed.includes('\\')) {
            return null;
        }
        try {
            const parsedUrl = new URL(trimmed, window.location.origin);
            if (parsedUrl.origin !== window.location.origin) return null;
            return parsedUrl.pathname + parsedUrl.search + parsedUrl.hash;
        } catch (e) {
            return null;
        }
    }

    function resolveDefaultTarget() {
        try {
            const raw = localStorage.getItem('gemsCredentials');
            if (raw) {
                const parsed = JSON.parse(raw);
                if (parsed && (parsed.username || parsed.demo)) {
                    return '/portal';
                }
            }
        } catch (e) {
            // Ignore malformed localStorage entries and fall back to login
        }
        return '/login';
    }

    async function fetchWithTimeout(url, timeoutMs) {
        const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
        const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
        try {
            const res = await fetch(url, {
                method: 'GET',
                cache: 'no-store',
                headers: { 'Accept': 'application/json' },
                signal: controller ? controller.signal : undefined
            });
            return res;
        } finally {
            if (timer) clearTimeout(timer);
        }
    }

    async function pingServerStatus() {
        lastPingTs = Date.now();
        try {
            let res = await fetchWithTimeout(HEALTH_ENDPOINT, REQUEST_TIMEOUT_MS);
            if (res.status === 404) {
                res = await fetchWithTimeout(FALLBACK_HEALTH_ENDPOINT, REQUEST_TIMEOUT_MS);
            }
            if (!res.ok) {
                return { ok: false, status: res.status, data: null };
            }
            const data = await res.json().catch(() => ({}));
            const ready = data.status === 'ready' || data.status === 'healthy' || data.success === true;
            return { ok: ready, status: res.status, data };
        } catch (err) {
            return { ok: false, status: 0, data: null };
        }
    }

    function startKeepAlive() {
        if (keepAliveStarted) return;
        keepAliveStarted = true;

        setInterval(() => {
            if (document.visibilityState !== 'hidden') {
                pingServerStatus();
            }
        }, KEEPALIVE_INTERVAL_MS);

        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'visible' && (Date.now() - lastPingTs) > 480000) {
                pingServerStatus();
            }
        });
    }

    function setStepState(stepEl, iconText, state) {
        if (!stepEl) return;
        stepEl.classList.remove('active', 'done');
        if (state) stepEl.classList.add(state);
        const iconSpan = stepEl.querySelector('.step-icon');
        if (iconSpan && iconText) iconSpan.textContent = iconText;
    }

    function initLoadingPage() {
        const headlineEl = document.getElementById('loadingHeadline');
        const detailEl = document.getElementById('loadingDetail');
        const pillEl = document.getElementById('serverStatusPill');
        const timerEl = document.getElementById('elapsedTimer');
        const attemptEl = document.getElementById('attemptCounter');
        const progressEl = document.getElementById('loadingProgress');
        const spinnerEl = document.getElementById('loadingSpinner');
        const retryBtn = document.getElementById('retryWakeBtn');
        const manualBtn = document.getElementById('continueManualBtn');

        const stepConnect = document.getElementById('stepConnect');
        const stepHealth = document.getElementById('stepHealth');
        const stepRedirect = document.getElementById('stepRedirect');

        const params = new URLSearchParams(window.location.search);
        const nextOverride = getSafeNextUrl(params.get('next'));
        const destination = nextOverride && nextOverride !== '/' && nextOverride !== '/loading'
            ? nextOverride
            : resolveDefaultTarget();

        if (manualBtn) {
            manualBtn.setAttribute('href', destination);
        }

        const startTime = Date.now();
        let stopped = false;
        let elapsedInterval = null;

        function updateElapsed() {
            if (!timerEl) return;
            const sec = Math.max(0, Math.floor((Date.now() - startTime) / 1000));
            timerEl.textContent = `Elapsed: ${sec}s`;
        }

        elapsedInterval = setInterval(updateElapsed, 1000);
        updateElapsed();

        async function runPollLoop() {
            stopped = false;
            if (retryBtn) retryBtn.hidden = true;
            if (spinnerEl) spinnerEl.classList.remove('ready', 'error');
            if (pillEl) {
                pillEl.className = 'status-pill';
                pillEl.textContent = 'Waking Server...';
            }

            setStepState(stepConnect, '⏳', 'active');
            setStepState(stepHealth, '•', '');
            setStepState(stepRedirect, '•', '');

            for (let attempt = 1; attempt <= MAX_ATTEMPTS && !stopped; attempt++) {
                if (attemptEl) attemptEl.textContent = `Check ${attempt}/${MAX_ATTEMPTS}`;
                if (progressEl) {
                    const pct = Math.min(82, 18 + attempt * 5);
                    progressEl.style.width = `${pct}%`;
                }
                if (attempt > 1 && detailEl) {
                    detailEl.textContent = `Render worker is starting up (retry ${attempt}/${MAX_ATTEMPTS})...`;
                }

                const result = await pingServerStatus();
                if (result.ok) {
                    stopped = true;
                    if (elapsedInterval) clearInterval(elapsedInterval);

                    setStepState(stepConnect, '✓', 'done');
                    setStepState(stepHealth, '✓', 'done');
                    setStepState(stepRedirect, '🚀', 'active');

                    if (spinnerEl) spinnerEl.classList.add('ready');
                    if (progressEl) progressEl.style.width = '100%';
                    if (pillEl) {
                        pillEl.className = 'status-pill online';
                        pillEl.textContent = 'Server Online';
                    }
                    if (headlineEl) headlineEl.textContent = 'Backend Ready!';
                    if (detailEl) {
                        const destLabel = destination === '/portal' ? 'Attendance Dashboard' : destination;
                        detailEl.textContent = `Opening ${destLabel}...`;
                    }

                    setTimeout(() => {
                        window.location.replace(destination);
                    }, 220);
                    return;
                }

                setStepState(stepConnect, '✓', 'done');
                setStepState(stepHealth, '⏳', 'active');

                if (attempt < MAX_ATTEMPTS) {
                    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS));
                }
            }

            if (elapsedInterval) clearInterval(elapsedInterval);
            if (spinnerEl) spinnerEl.classList.add('error');
            if (pillEl) {
                pillEl.className = 'status-pill error';
                pillEl.textContent = 'Wake Timed Out';
            }
            if (headlineEl) headlineEl.textContent = 'Server is still waking up';
            if (detailEl) {
                detailEl.textContent = 'Render Free Tier can take up to 60s after sleeping. Click Retry or continue manually.';
            }
            if (retryBtn) retryBtn.hidden = false;
        }

        if (retryBtn) {
            retryBtn.addEventListener('click', () => {
                runPollLoop();
            });
        }

        runPollLoop();
    }

    async function initIndexPage() {
        const badgeEl = document.getElementById('indexHealthBadge');
        const detailEl = document.getElementById('indexHealthDetail');
        const primaryActionEl = document.getElementById('indexPrimaryAction');

        if (primaryActionEl) {
            const target = resolveDefaultTarget();
            primaryActionEl.setAttribute('href', target);
            primaryActionEl.textContent = target === '/portal' ? '📊 Open My Portal' : '🔐 Sign In with GEMS';
        }

        const result = await pingServerStatus();
        if (badgeEl) {
            if (result.ok) {
                badgeEl.className = 'status-pill online';
                badgeEl.textContent = 'Server Online';
                if (detailEl && result.data && typeof result.data.uptime_seconds === 'number') {
                    detailEl.textContent = `Uptime: ${result.data.uptime_seconds}s • Auto keep-alive active while open`;
                }
            } else {
                badgeEl.className = 'status-pill error';
                badgeEl.textContent = 'Waking Server...';
                if (detailEl) detailEl.textContent = 'Retrying backend health check in background...';
            }
        }
        startKeepAlive();
    }

    document.addEventListener('DOMContentLoaded', () => {
        const mode = (document.body && document.body.getAttribute('data-page-mode')) || 'keepalive';
        if (mode === 'loading') {
            initLoadingPage();
        } else if (mode === 'index') {
            initIndexPage();
        } else {
            startKeepAlive();
        }
    });
})();

/**
 * botyaraemoji — Emoji Picker App
 * Main JavaScript module
 */

(function () {
    'use strict';

    /* ================================================
       CONFIGURATION
       ================================================ */

    // Theme accent mappings — unique accents per theme
    const THEME_ACCENTS = {
        mocha:     ['green','teal','blue','mauve','pink','peach','yellow','red'],
        macchiato: ['lavender','blue','teal','green','pink','mauve','peach','red'],
        frappe:    ['peach','green','blue','mauve','pink','teal','yellow','red'],
        latte:     ['pink','mauve','blue','green','teal','peach','red','yellow'],
        'nord-dark':  ['frost','blue','cyan','green','purple','red','orange','yellow'],
        'nord-light': ['blue','frost','cyan','green','purple','red','orange','yellow'],
        dracula:   ['purple','pink','green','cyan','orange','red','yellow','blue'],
        rosepine:  ['gold','rose','iris','foam','pine','love','subtle','text'],
    };

    // Default accent per theme (first in array)
    const DEFAULT_ACCENTS = {};
    for (const [theme, accents] of Object.entries(THEME_ACCENTS)) {
        DEFAULT_ACCENTS[theme] = accents[0];
    }

    // Accent display colors for the palette buttons
    const ACCENT_COLORS = {
        // Mocha
        green:    '#a6e3a1', teal:     '#94e2d5', blue:     '#89b4fa',
        mauve:    '#cba6f7', pink:     '#f5c2e7', peach:    '#fab387',
        yellow:   '#f9e2af', red:      '#f38ba8',
        // Macchiato additions
        lavender: '#b7bdf8',
        // Nord
        frost:    '#88c0d0', cyan:     '#8fbcbb', purple:   '#b48ead',
        orange:   '#d08770',
        // Rosé Pine
        gold:     '#f6c177', rose:     '#ebbcba', iris:     '#c4a7e7',
        foam:     '#9ccfd8', pine:     '#31748f', love:     '#eb6f92',
        subtle:   '#908caa', text:     '#e0def4',
    };

    // Theme-specific accent colors (overrides for accuracy)
    const THEME_ACCENT_COLORS = {
        mocha:     { green:'#a6e3a1', teal:'#94e2d5', blue:'#89b4fa', mauve:'#cba6f7', pink:'#f5c2e7', peach:'#fab387', yellow:'#f9e2af', red:'#f38ba8' },
        macchiato: { lavender:'#b7bdf8', blue:'#8aadf4', teal:'#8bd5ca', green:'#a6da95', pink:'#f5bde6', mauve:'#c6a0f6', peach:'#f5a97f', red:'#ed8796' },
        frappe:    { peach:'#ef9f76', green:'#a6d189', blue:'#8caaee', mauve:'#ca9ee6', pink:'#f4b8e4', teal:'#81c8be', yellow:'#e5c890', red:'#e78284' },
        latte:     { pink:'#ea76cb', mauve:'#8839ef', blue:'#1e66f5', green:'#40a02b', teal:'#179299', peach:'#fe640b', red:'#d20f39', yellow:'#df8e1d' },
        'nord-dark':  { frost:'#88c0d0', blue:'#5e81ac', cyan:'#8fbcbb', green:'#a3be8c', purple:'#b48ead', red:'#bf616a', orange:'#d08770', yellow:'#ebcb8b' },
        'nord-light': { blue:'#5e81ac', frost:'#88c0d0', cyan:'#8fbcbb', green:'#a3be8c', purple:'#b48ead', red:'#bf616a', orange:'#d08770', yellow:'#ebcb8b' },
        dracula:   { purple:'#bd93f9', pink:'#ff79c6', green:'#50fa7b', cyan:'#8be9fd', orange:'#ffb86c', red:'#ff5555', yellow:'#f1fa8c', blue:'#6272a4' },
        rosepine:  { gold:'#f6c177', rose:'#ebbcba', iris:'#c4a7e7', foam:'#9ccfd8', pine:'#31748f', love:'#eb6f92', subtle:'#908caa', text:'#e0def4' },
    };

    const THEMES = Object.keys(THEME_ACCENTS);
    const LANGS = ['en', 'ru'];

    // Translations
    const I18N = {
        en: {
            search_placeholder: 'Search by name, tag or slang…',
            recent: 'Recent',
            no_recent: 'No recent emojis yet. Click an emoji to copy it!',
            copied: 'Copied!',
            settings: 'Settings',
            language: 'Language',
            theme: 'Theme',
            accent_color: 'Accent Color',
            no_results: 'No emojis found',
            no_results_hint: 'Try a different word — English and Russian both work',
            search_results_title: 'Search results',
            searching: 'Searching…',
            search_results_count: '{total} found',
            search_partial: 'Showing the first {shown} of {total}',
            load_error: 'Could not load the emoji catalog',
            retry: 'Retry',
            clear_search: 'Clear search',
            open_settings: 'Open settings',
            close_settings: 'Close settings',
            emoji_label: 'Copy {name}',
        },
        ru: {
            search_placeholder: 'Поиск по названию, тегу или сленгу…',
            recent: 'Недавние',
            no_recent: 'Пока нет недавних эмодзи. Нажмите на эмодзи, чтобы скопировать!',
            copied: 'Скопировано!',
            settings: 'Настройки',
            language: 'Язык',
            theme: 'Тема',
            accent_color: 'Цвет акцента',
            no_results: 'Эмодзи не найдены',
            no_results_hint: 'Попробуйте другое слово — английский и русский оба работают',
            search_results_title: 'Результаты поиска',
            searching: 'Ищу…',
            search_results_count: 'Найдено: {total}',
            search_partial: 'Показаны первые {shown} из {total}',
            load_error: 'Не удалось загрузить каталог эмодзи',
            retry: 'Повторить',
            clear_search: 'Очистить поиск',
            open_settings: 'Открыть настройки',
            close_settings: 'Закрыть настройки',
            emoji_label: 'Скопировать {name}',
        }
    };

    const t = (key, fallback) => (I18N[state.lang] || I18N.en)[key] || fallback || key;

    const SEARCH_LIMIT = 240;
    const SEARCH_DEBOUNCE_MS = 120;
    const MAX_RECENT = 32;
    const REDUCED_MOTION = window.matchMedia
        ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
        : false;

    /* ================================================
       STATE
       ================================================ */

    const state = {
        lang: 'en',
        theme: 'mocha',
        accent: 'green',
        recent: [],
        emojiData: [],
        emojiSet: new Set(),
        searchQuery: '',
        searchActive: false,
    };

    let toastTimeout = null;
    let saveTimeout = null;
    let settingsHideTimer = null;
    let settingsDirty = false;
    let searchTimer = null;
    let searchController = null;
    let searchSeq = 0;
    let composing = false;
    let savedScrollY = 0;
    let scrollRAF = null;
    const metrics = { header: 0, search: 0, tabs: 0 };

    /* ================================================
       DOM ELEMENTS
       ================================================ */

    const $ = (sel) => document.querySelector(sel);

    const els = {
        html: $('html'),
        header: $('.header'),
        searchWrap: $('.search-wrap'),
        searchInput: $('#searchInput'),
        searchClear: $('#searchClear'),
        categoryTabs: $('#categoryTabs'),
        mainContent: $('#mainContent'),
        toast: $('#toast'),
        toastEmoji: $('#toastEmoji'),
        settingsToggle: $('#settingsToggle'),
        settingsOverlay: $('#settingsOverlay'),
        settingsPanel: $('#settingsPanel'),
        settingsClose: $('#settingsClose'),
        langOptions: $('#langOptions'),
        themeGrid: $('#themeGrid'),
        accentGrid: $('#accentGrid'),
        recentGrid: $('#grid-recent'),
        recentSection: $('#section-recent'),
        searchSection: $('#section-search'),
        searchTitle: $('#searchTitle'),
        searchGrid: $('#grid-search'),
        searchStatus: $('#searchStatus'),
    };

    /* ================================================
       INITIALIZATION
       ================================================ */

    async function init() {
        detectLanguage();
        await loadSettings();
        await loadEmojis();
        applyTheme();
        applyLanguage();
        buildCategoryTabs();
        buildEmojiSections();
        renderRecent();
        bindEvents();
        syncStickyMetrics();
    }

    function detectLanguage() {
        const nav = navigator.languages && navigator.languages[0]
            ? navigator.languages[0]
            : (navigator.language || 'en');
        state.lang = String(nav).toLowerCase().startsWith('ru') ? 'ru' : 'en';
    }

    /* ================================================
       API CALLS
       ================================================ */

    async function loadSettings() {
        try {
            const resp = await fetch('/api/settings', { headers: { Accept: 'application/json' } });
            if (!resp.ok) return;
            const data = await resp.json();
            if (!data || typeof data !== 'object' || Array.isArray(data)) return;

            if (typeof data.lang === 'string' && LANGS.includes(data.lang)) state.lang = data.lang;
            if (typeof data.theme === 'string' && THEMES.includes(data.theme)) state.theme = data.theme;
            if (typeof data.accent === 'string' && /^[a-z][a-z-]{0,19}$/.test(data.accent)) {
                state.accent = data.accent;
            }
            if (Array.isArray(data.recent)) {
                state.recent = data.recent
                    .filter((item) => typeof item === 'string' && item.length > 0 && item.length <= 32)
                    .filter((item, index, list) => list.indexOf(item) === index)
                    .slice(0, MAX_RECENT);
            }
        } catch (e) {
            console.warn('Could not load settings:', e);
        }
    }

    function settingsPayload() {
        return {
            lang: state.lang,
            theme: state.theme,
            accent: state.accent,
            recent: state.recent,
        };
    }

    function saveSettings() {
        settingsDirty = true;
        clearTimeout(saveTimeout);
        saveTimeout = setTimeout(sendSettings, 300);
    }

    function sendSettings() {
        clearTimeout(saveTimeout);
        if (!settingsDirty) return;
        settingsDirty = false;
        fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(settingsPayload()),
            keepalive: true,
        }).catch((e) => console.warn('Could not save settings:', e));
    }

    // Flush pending settings when the tab goes away.
    function flushSettings() {
        if (!settingsDirty) return;
        const body = JSON.stringify(settingsPayload());
        clearTimeout(saveTimeout);
        settingsDirty = false;
        if (navigator.sendBeacon) {
            const blob = new Blob([body], { type: 'application/json' });
            if (navigator.sendBeacon('/api/settings', blob)) return;
        }
        // sendBeacon unavailable/rejected: fall back to a keepalive fetch.
        fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body,
            keepalive: true,
        }).catch((e) => console.warn('Could not save settings:', e));
    }

    async function loadEmojis() {
        try {
            const resp = await fetch('/api/emojis', { headers: { Accept: 'application/json' } });
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
            const data = await resp.json();
            if (!Array.isArray(data)) throw new Error('Unexpected payload');
            state.emojiData = data;
            state.emojiSet = new Set();
            data.forEach((cat) => {
                (cat.emojis || []).forEach((emoji) => state.emojiSet.add(emoji));
            });
            // Drop recents that are no longer part of the catalog.
            state.recent = state.recent.filter((emoji) => state.emojiSet.has(emoji));
        } catch (e) {
            console.error('Could not load emojis:', e);
            state.emojiData = [];
            state.emojiSet = new Set();
            showLoadError();
        }
    }

    function showLoadError() {
        els.mainContent.innerHTML = '';
        const wrap = document.createElement('div');
        wrap.className = 'empty-state';
        const text = document.createElement('p');
        text.textContent = t('load_error');
        const retry = document.createElement('button');
        retry.type = 'button';
        retry.className = 'option-btn';
        retry.style.marginTop = '12px';
        retry.textContent = t('retry');
        retry.addEventListener('click', () => window.location.reload());
        wrap.append(text, retry);
        els.mainContent.appendChild(wrap);
    }

    /* ================================================
       THEME & LANGUAGE
       ================================================ */

    function applyTheme() {
        els.html.setAttribute('data-theme', state.theme);

        // Validate accent is available for this theme
        const available = THEME_ACCENTS[state.theme] || ['green'];
        if (!available.includes(state.accent)) {
            state.accent = DEFAULT_ACCENTS[state.theme] || available[0];
        }
        els.html.setAttribute('data-accent', state.accent);

        updateThemeButtons();
        updateAccentPalette();
    }

    function applyLanguage() {
        document.documentElement.lang = state.lang;

        document.querySelectorAll('[data-i18n]').forEach((el) => {
            const key = el.getAttribute('data-i18n');
            const value = t(key, '');
            if (value) el.textContent = value;
        });
        document.querySelectorAll('[data-i18n-placeholder]').forEach((el) => {
            const key = el.getAttribute('data-i18n-placeholder');
            const value = t(key, '');
            if (value) el.placeholder = value;
        });
        document.querySelectorAll('[data-i18n-aria]').forEach((el) => {
            const key = el.getAttribute('data-i18n-aria');
            const value = t(key, '');
            if (value) el.setAttribute('aria-label', value);
        });

        // Section titles follow the language.
        state.emojiData.forEach((cat) => {
            const section = document.getElementById(`section-${cat.id}`);
            if (!section) return;
            const titleEl = section.querySelector('.section-title');
            if (titleEl) titleEl.textContent = state.lang === 'ru' ? cat.name_ru : cat.name_en;
        });

        updateLangButtons();
        updateSectionTitles();
        renderRecent();

        // Keep the current search in sync with the new language.
        if (state.searchActive) runSearch(state.searchQuery);
    }

    function updateSectionTitles() {
        document.querySelectorAll('.tab-btn[data-category]').forEach((btn) => {
            const id = btn.getAttribute('data-category');
            if (id === 'recent') {
                btn.title = t('recent');
                return;
            }
            const cat = state.emojiData.find((item) => item.id === id);
            if (cat) btn.title = state.lang === 'ru' ? cat.name_ru : cat.name_en;
        });
    }

    /* ================================================
       STICKY LAYOUT METRICS
       ================================================ */

    function syncStickyMetrics() {
        metrics.header = els.header ? els.header.offsetHeight : 0;
        metrics.search = els.searchWrap ? els.searchWrap.offsetHeight : 0;
        metrics.tabs = els.categoryTabs ? els.categoryTabs.offsetHeight : 0;

        const root = document.documentElement.style;
        root.setProperty('--header-h', `${metrics.header}px`);
        root.setProperty('--search-h', `${metrics.search}px`);
        root.setProperty('--tabs-h', `${metrics.tabs}px`);
    }

    // Everything sticky above the emoji grid: header + search + category tabs.
    function stickyOffset() {
        return metrics.header + metrics.search + metrics.tabs;
    }

    /* ================================================
       BUILD UI
       ================================================ */

    function buildCategoryTabs() {
        const currentActive = els.categoryTabs.querySelector('.tab-btn.active');
        const activeId = currentActive
            ? (currentActive.getAttribute('data-category') || 'recent')
            : 'recent';

        els.categoryTabs.querySelectorAll('[data-category]:not([data-category="recent"])')
            .forEach((el) => el.remove());

        state.emojiData.forEach((cat) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'tab-btn';
            btn.setAttribute('data-category', cat.id);
            btn.title = state.lang === 'ru' ? cat.name_ru : cat.name_en;
            btn.setAttribute('aria-label', btn.title);
            btn.textContent = cat.icon;
            els.categoryTabs.appendChild(btn);
        });

        const restore = els.categoryTabs.querySelector(`.tab-btn[data-category="${activeId}"]`);
        if (restore) restore.classList.add('active');
    }

    function buildEmojiSections() {
        els.mainContent.querySelectorAll('.emoji-section:not(#section-recent):not(#section-search)')
            .forEach((el) => el.remove());

        const searchSection = els.searchSection;

        state.emojiData.forEach((cat) => {
            const section = document.createElement('section');
            section.className = 'emoji-section';
            section.id = `section-${cat.id}`;

            const title = document.createElement('h2');
            title.className = 'section-title';
            title.textContent = state.lang === 'ru' ? cat.name_ru : cat.name_en;

            const grid = document.createElement('div');
            grid.className = 'emoji-grid';
            grid.id = `grid-${cat.id}`;

            const seen = new Set();
            (cat.emojis || []).forEach((emoji) => {
                if (seen.has(emoji)) return;
                seen.add(emoji);
                grid.appendChild(createEmojiButton(emoji));
            });

            section.append(title, grid);
            els.mainContent.appendChild(section);
        });

        // Keep the search section at the bottom of the container (hidden).
        if (searchSection && searchSection.parentNode === els.mainContent) {
            els.mainContent.appendChild(searchSection);
        }
    }

    function createEmojiButton(emoji, label) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'emoji-btn';
        btn.textContent = emoji;
        btn.setAttribute('data-emoji', emoji);
        btn.setAttribute('aria-label', label ? t('emoji_label').replace('{name}', label) : emoji);
        if (label) btn.title = label;
        return btn;
    }

    function createSearchResultButton(result) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'emoji-btn emoji-result';
        btn.setAttribute('data-emoji', result.emoji);
        btn.title = result.name || result.emoji;
        btn.setAttribute('aria-label', result.name
            ? t('emoji_label').replace('{name}', result.name)
            : result.emoji);

        const glyph = document.createElement('span');
        glyph.className = 'emoji-glyph';
        glyph.setAttribute('aria-hidden', 'true');
        glyph.textContent = result.emoji;

        const label = document.createElement('span');
        label.className = 'emoji-label';
        label.textContent = result.name || '';

        btn.append(glyph, label);
        return btn;
    }

    /* ================================================
       RECENT EMOJIS
       ================================================ */

    function renderRecent() {
        if (!els.recentGrid) return;
        els.recentGrid.innerHTML = '';
        if (state.recent.length === 0) {
            const emptyDiv = document.createElement('div');
            emptyDiv.className = 'empty-state';
            emptyDiv.setAttribute('data-i18n', 'no_recent');
            emptyDiv.textContent = t('no_recent');
            els.recentGrid.appendChild(emptyDiv);
        } else {
            state.recent.forEach((emoji) => {
                els.recentGrid.appendChild(createEmojiButton(emoji));
            });
        }
        if (state.searchActive) els.recentSection.classList.add('hidden');
    }

    function addToRecent(emoji) {
        state.recent = state.recent.filter((item) => item !== emoji);
        state.recent.unshift(emoji);
        if (state.recent.length > MAX_RECENT) {
            state.recent = state.recent.slice(0, MAX_RECENT);
        }
        renderRecent();
        saveSettings();
    }

    /* ================================================
       COPY & TOAST
       ================================================ */

    async function copyEmoji(emoji, btnElement) {
        let copied = false;
        try {
            await navigator.clipboard.writeText(emoji);
            copied = true;
        } catch (e) {
            copied = legacyCopy(emoji);
        }

        if (!copied) return;

        addToRecent(emoji);
        showToast(emoji);

        if (btnElement) {
            btnElement.classList.add('copied');
            setTimeout(() => btnElement.classList.remove('copied'), 400);
        }
    }

    function legacyCopy(text) {
        try {
            const area = document.createElement('textarea');
            area.value = text;
            area.setAttribute('readonly', '');
            area.style.position = 'fixed';
            area.style.top = '-1000px';
            area.style.opacity = '0';
            document.body.appendChild(area);
            area.select();
            const ok = document.execCommand('copy');
            document.body.removeChild(area);
            return ok;
        } catch (e) {
            console.warn('Copy failed:', e);
            return false;
        }
    }

    function showToast(emoji) {
        els.toastEmoji.textContent = emoji;
        els.toast.classList.add('show');

        clearTimeout(toastTimeout);
        toastTimeout = setTimeout(() => {
            els.toast.classList.remove('show');
        }, 1500);
    }

    /* ================================================
       SEARCH
       ================================================ */

    function onSearchInput(value) {
        if (composing) return;
        state.searchQuery = value;
        els.searchClear.classList.toggle('hidden', value.length === 0);
        clearTimeout(searchTimer);
        searchTimer = setTimeout(() => runSearch(value), SEARCH_DEBOUNCE_MS);
    }

    function runSearch(rawQuery) {
        const query = String(rawQuery || '').trim();
        state.searchQuery = rawQuery;

        if (!query) {
            // Cancel an in-flight request so its results cannot repopulate the
            // grid after the view has been reset.
            if (searchController) {
                searchController.abort();
                searchController = null;
            }
            searchSeq++;
            resetSearchView();
            return;
        }

        enterSearchView();

        if (searchController) searchController.abort();
        const controller = new AbortController();
        searchController = controller;
        const seq = ++searchSeq;

        if (!els.searchGrid.childElementCount) {
            setSearchStatus(t('searching'));
        }

        const url = `/api/search?q=${encodeURIComponent(query)}`
            + `&lang=${encodeURIComponent(state.lang)}&limit=${SEARCH_LIMIT}`;

        fetch(url, { signal: controller.signal, headers: { Accept: 'application/json' } })
            .then((resp) => {
                if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
                return resp.json();
            })
            .then((data) => {
                if (seq !== searchSeq) return;
                renderSearchResults(data, query);
            })
            .catch((err) => {
                if (err && err.name === 'AbortError') return;
                if (seq !== searchSeq) return;
                console.warn('Search failed:', err);
                renderSearchError(query);
            });
    }

    function enterSearchView() {
        if (!state.searchActive) {
            savedScrollY = window.scrollY;
            state.searchActive = true;
        }
        els.recentSection.classList.add('hidden');
        state.emojiData.forEach((cat) => {
            const section = document.getElementById(`section-${cat.id}`);
            if (section) section.classList.add('hidden');
        });
        els.searchSection.classList.remove('hidden');
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));

        if (window.scrollY > stickyOffset()) {
            window.scrollTo({ top: 0, behavior: 'auto' });
        }
    }

    function resetSearchView() {
        if (state.searchActive) {
            state.searchActive = false;
            window.scrollTo({ top: savedScrollY, behavior: 'auto' });
        }
        state.searchQuery = '';
        els.searchSection.classList.add('hidden');
        els.recentSection.classList.remove('hidden');
        state.emojiData.forEach((cat) => {
            const section = document.getElementById(`section-${cat.id}`);
            if (section) section.classList.remove('hidden');
        });
        setSearchStatus('');
        els.searchGrid.innerHTML = '';
        activateTab('recent', { scroll: false });
    }

    function renderSearchResults(data, query) {
        const results = Array.isArray(data.results) ? data.results : [];
        const total = typeof data.total === 'number' ? data.total : results.length;

        els.searchGrid.innerHTML = '';
        els.searchTitle.textContent = `${t('search_results_title')} · «${query}»`;

        if (results.length === 0) {
            const empty = document.createElement('div');
            empty.className = 'no-results';
            const emoji = document.createElement('span');
            emoji.className = 'no-results-emoji';
            emoji.textContent = '🔍';
            const text = document.createElement('span');
            text.className = 'no-results-text';
            text.textContent = t('no_results');
            const hint = document.createElement('small');
            hint.textContent = t('no_results_hint');
            text.appendChild(document.createElement('br'));
            text.appendChild(hint);
            empty.append(emoji, text);
            els.searchGrid.appendChild(empty);
            setSearchStatus('');
            return;
        }

        const fragment = document.createDocumentFragment();
        results.forEach((result) => fragment.appendChild(createSearchResultButton(result)));
        els.searchGrid.appendChild(fragment);

        if (data.truncated) {
            setSearchStatus(t('search_partial')
                .replace('{shown}', String(results.length))
                .replace('{total}', String(total)));
        } else {
            setSearchStatus(t('search_results_count').replace('{total}', String(total)));
        }
    }

    function renderSearchError(query) {
        els.searchGrid.innerHTML = '';
        els.searchTitle.textContent = `${t('search_results_title')} · «${query}»`;
        const empty = document.createElement('div');
        empty.className = 'no-results';
        empty.textContent = t('load_error');
        els.searchGrid.appendChild(empty);
        setSearchStatus('');
    }

    function setSearchStatus(text) {
        if (!text) {
            els.searchStatus.textContent = '';
            els.searchStatus.classList.add('hidden');
            return;
        }
        els.searchStatus.textContent = text;
        els.searchStatus.classList.remove('hidden');
    }

    function clearSearch(focusInput) {
        clearTimeout(searchTimer);
        if (searchController) {
            searchController.abort();
            searchController = null;
        }
        searchSeq++;
        els.searchInput.value = '';
        els.searchClear.classList.add('hidden');
        resetSearchView();
        if (focusInput) els.searchInput.focus();
    }

    /* ================================================
       CATEGORY NAVIGATION
       ================================================ */

    function activateTab(categoryId, options) {
        const opts = options || {};
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
        const btn = document.querySelector(`.tab-btn[data-category="${categoryId}"]`);
        if (btn) {
            btn.classList.add('active');
            scrollTabIntoView(btn);
        }

        if (opts.scroll === false) return;

        const section = document.getElementById(`section-${categoryId}`);
        if (!section) return;
        const y = section.getBoundingClientRect().top + window.scrollY - stickyOffset() - 4;
        window.scrollTo({ top: Math.max(0, y), behavior: REDUCED_MOTION ? 'auto' : 'smooth' });
    }

    function scrollTabIntoView(btn) {
        const strip = els.categoryTabs;
        if (!strip || strip.scrollWidth <= strip.clientWidth) return;
        const stripRect = strip.getBoundingClientRect();
        const btnRect = btn.getBoundingClientRect();
        const target = strip.scrollLeft + (btnRect.left - stripRect.left)
            - (strip.clientWidth - btnRect.width) / 2;
        strip.scrollTo({
            left: Math.max(0, target),
            behavior: REDUCED_MOTION ? 'auto' : 'smooth',
        });
    }

    let lastActiveTab = null;

    // Update the active tab while scrolling (one smooth update per change).
    function updateActiveTabOnScroll() {
        if (state.searchActive || state.searchQuery.trim()) return;

        const threshold = stickyOffset() + 12;
        let activeId = 'recent';

        const allSections = ['recent', ...state.emojiData.map((cat) => cat.id)];
        for (const id of allSections) {
            const section = document.getElementById(`section-${id}`);
            if (!section || section.classList.contains('hidden')) continue;
            if (section.getBoundingClientRect().top <= threshold) activeId = id;
        }

        if (activeId === lastActiveTab) return;
        lastActiveTab = activeId;

        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
        const btn = document.querySelector(`.tab-btn[data-category="${activeId}"]`);
        if (btn) {
            btn.classList.add('active');
            scrollTabIntoView(btn);
        }
    }

    /* ================================================
       SETTINGS PANEL
       ================================================ */

    function openSettings() {
        // A close scheduled just before this must not hide the freshly opened panel.
        if (settingsHideTimer) {
            clearTimeout(settingsHideTimer);
            settingsHideTimer = null;
        }
        els.settingsOverlay.classList.remove('hidden');
        requestAnimationFrame(() => {
            els.settingsOverlay.classList.add('visible');
        });
        els.settingsToggle.setAttribute('aria-expanded', 'true');
        updateThemeButtons();
        updateAccentPalette();
        updateLangButtons();
        els.settingsClose.focus();
    }

    function closeSettings() {
        els.settingsOverlay.classList.remove('visible');
        els.settingsToggle.setAttribute('aria-expanded', 'false');
        settingsHideTimer = setTimeout(() => {
            settingsHideTimer = null;
            els.settingsOverlay.classList.add('hidden');
        }, 350);
        els.settingsToggle.focus();
    }

    function updateLangButtons() {
        document.querySelectorAll('#langOptions .option-btn').forEach((btn) => {
            const active = btn.getAttribute('data-lang') === state.lang;
            btn.classList.toggle('active', active);
            btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
    }

    function updateThemeButtons() {
        document.querySelectorAll('.theme-btn').forEach((btn) => {
            const active = btn.getAttribute('data-theme') === state.theme;
            btn.classList.toggle('active', active);
            btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
    }

    function updateAccentPalette() {
        els.accentGrid.innerHTML = '';
        const accents = THEME_ACCENTS[state.theme] || [];
        const colors = THEME_ACCENT_COLORS[state.theme] || {};

        accents.forEach((accentName) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'accent-btn';
            btn.setAttribute('data-accent', accentName);
            btn.style.background = colors[accentName] || ACCENT_COLORS[accentName] || '#888';
            btn.title = accentName;
            btn.setAttribute('aria-label', accentName);
            const active = accentName === state.accent;
            btn.classList.toggle('active', active);
            btn.setAttribute('aria-pressed', active ? 'true' : 'false');
            els.accentGrid.appendChild(btn);
        });
    }

    /* ================================================
       EVENT BINDING
       ================================================ */

    function bindEvents() {
        // Search
        els.searchInput.addEventListener('compositionstart', () => { composing = true; });
        els.searchInput.addEventListener('compositionend', (e) => {
            composing = false;
            onSearchInput(e.target.value);
        });
        els.searchInput.addEventListener('input', (e) => onSearchInput(e.target.value));
        els.searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                e.preventDefault();
                clearSearch(true);
            }
        });

        els.searchClear.addEventListener('click', () => clearSearch(true));

        // Emoji click (delegated) — covers recent, catalog and search results.
        els.mainContent.addEventListener('click', (e) => {
            const btn = e.target.closest('.emoji-btn');
            if (!btn) return;
            const emoji = btn.getAttribute('data-emoji');
            if (emoji) copyEmoji(emoji, btn);
        });

        // Category tabs
        els.categoryTabs.addEventListener('click', (e) => {
            const btn = e.target.closest('.tab-btn');
            if (!btn) return;
            const cat = btn.getAttribute('data-category');
            if (!cat) return;
            if (els.searchInput.value.trim()) clearSearch(false);
            activateTab(cat);
        });

        // Scroll tracking
        window.addEventListener('scroll', () => {
            if (scrollRAF) cancelAnimationFrame(scrollRAF);
            scrollRAF = requestAnimationFrame(updateActiveTabOnScroll);
        }, { passive: true });

        // Settings
        els.settingsToggle.addEventListener('click', openSettings);
        els.settingsClose.addEventListener('click', closeSettings);
        els.settingsOverlay.addEventListener('click', (e) => {
            if (e.target === els.settingsOverlay) closeSettings();
        });

        // Language
        els.langOptions.addEventListener('click', (e) => {
            const btn = e.target.closest('.option-btn');
            if (!btn) return;
            const lang = btn.getAttribute('data-lang');
            if (!LANGS.includes(lang) || lang === state.lang) return;
            state.lang = lang;
            applyLanguage();
            buildCategoryTabs();
            updateSectionTitles();
            updateLangButtons();
            renderRecent();
            saveSettings();
        });

        // Theme
        els.themeGrid.addEventListener('click', (e) => {
            const btn = e.target.closest('.theme-btn');
            if (!btn) return;
            const theme = btn.getAttribute('data-theme');
            if (!THEMES.includes(theme)) return;
            state.theme = theme;
            applyTheme();
            saveSettings();
        });

        // Accent
        els.accentGrid.addEventListener('click', (e) => {
            const btn = e.target.closest('.accent-btn');
            if (!btn) return;
            state.accent = btn.getAttribute('data-accent');
            els.html.setAttribute('data-accent', state.accent);
            updateAccentPalette();
            saveSettings();
        });

        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && !els.settingsOverlay.classList.contains('hidden')) {
                closeSettings();
                return;
            }
            const typing = e.target instanceof HTMLElement
                && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA'
                    || e.target.isContentEditable);
            if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey
                && e.key.toLowerCase() === 'k') {
                e.preventDefault();
                els.searchInput.focus();
                els.searchInput.select();
                return;
            }
            if (e.key === '/' && !typing) {
                e.preventDefault();
                els.searchInput.focus();
            }
        });

        // Layout metrics
        window.addEventListener('resize', () => requestAnimationFrame(syncStickyMetrics));
        window.addEventListener('orientationchange', () => setTimeout(syncStickyMetrics, 150));
        if (typeof ResizeObserver !== 'undefined') {
            const observer = new ResizeObserver(() => syncStickyMetrics());
            [els.header, els.searchWrap, els.categoryTabs].forEach((el) => {
                if (el) observer.observe(el);
            });
        }

        // Never lose the last settings change.
        window.addEventListener('pagehide', flushSettings);
        document.addEventListener('visibilitychange', () => {
            if (document.visibilityState === 'hidden') flushSettings();
        });
    }

    /* ================================================
       START
       ================================================ */

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

})();

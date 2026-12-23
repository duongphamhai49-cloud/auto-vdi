// ==UserScript==
// @name         Gemini Auto @Skill Tagger
// @namespace    http://tampermonkey.net/
// @version      1.0.0
// @description  Dán prompt chứa nhiều @skill (vd: "Sử dụng @skill1 sau đó @skill2") vào Gemini và tự động tag từng skill nhanh chóng.
// @author       Antigravity
// @match        https://gemini.google.com/*
// @grant        GM_setClipboard
// @run-at       document-idle
// ==/UserScript==

(function () {
    'use strict';

    if (window.__GEMINI_AUTOSKILL_LOADED__) return;
    window.__GEMINI_AUTOSKILL_LOADED__ = true;

    const STORAGE_ENABLED = 'gemini_autoskill_enabled_v1';
    const STORAGE_COLLAPSED = 'gemini_autoskill_collapsed_v1';

    const TIMING = {
        menuOpenTimeoutMs: 380,
        partialSettleWaitMs: 65,
        itemFindTimeoutMs: 480,
        menuCloseTimeoutMs: 120,
        enterCloseTimeoutMs: 220,
        postChipWaitMs: 16,
        pollIntervalMs: 10
    };

    const STATE = {
        enabled: loadBool(STORAGE_ENABLED, true),
        collapsed: loadBool(STORAGE_COLLAPSED, true),
        isProcessing: false,
        lastStatus: 'Sẵn sàng'
    };

    // Regex khớp @skill đứng đầu dòng hoặc sau khoảng trắng / dấu mở ngoặc-nháy,
    // bỏ qua email (test@gmail.com) và URL path (example.com/@user).
    const SKILL_TOKEN_REGEX = /(?:^|(?<=[\s(\[{"'“‘]))@([\p{L}\p{N}](?:[\p{L}\p{N}_-]|(?:\.(?=[\p{L}\p{N}])))*)/gu;

    const EDITOR_SELECTORS = [
        'rich-textarea div.ql-editor[contenteditable="true"][role="textbox"]',
        'rich-textarea div.ql-editor[contenteditable="true"]',
        'rich-textarea [contenteditable="true"]',
        'div.ql-editor.textarea[contenteditable="true"]',
        'div.ql-editor[contenteditable="true"][role="textbox"]'
    ];

    const EXCLUDED_OPTION_SELECTORS = [
        '.at-mentions-v2-ineligible-disclaimer',
        '[data-item-key^="action:"]',
        '[aria-disabled="true"]',
        '[disabled]'
    ];

    const PRIMARY_OPTION_SELECTOR = [
        '[role="option"]',
        '[role="menuitem"]',
        '[role="listitem"]',
        'mat-option',
        'mat-list-item',
        'button',
        'a[href]',
        '[tabindex="0"]',
        '[tabindex="-1"]',
        'li'
    ].join(', ');

    function loadBool(key, fallback) {
        try {
            const raw = localStorage.getItem(key);
            if (raw === 'true') return true;
            if (raw === 'false') return false;
        } catch (_) {}
        return fallback;
    }

    function saveBool(key, val) {
        try {
            localStorage.setItem(key, val ? 'true' : 'false');
        } catch (_) {}
    }

    function sleep(ms) {
        return new Promise((resolve) => setTimeout(resolve, ms));
    }

    function isElementVisible(el) {
        if (!el || !el.isConnected) return false;
        const style = window.getComputedStyle(el);
        if (!style || style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    }

    function matchesEditor(el) {
        if (!el || el.nodeType !== 1) return false;
        for (const sel of EDITOR_SELECTORS) {
            try {
                if (el.matches(sel)) return true;
            } catch (_) {}
        }
        return false;
    }

    function findEditorFromNode(node) {
        if (!node) return null;
        let cur = node.nodeType === 3 ? node.parentElement : node;
        while (cur && cur.nodeType === 1) {
            if (matchesEditor(cur)) return cur;
            cur = cur.parentElement;
        }
        return null;
    }

    function findGeminiEditor(event) {
        if (event) {
            if (typeof event.composedPath === 'function') {
                const path = event.composedPath();
                for (const item of path) {
                    const hit = findEditorFromNode(item);
                    if (hit && isElementVisible(hit)) return hit;
                }
            }
            const targetHit = findEditorFromNode(event.target);
            if (targetHit && isElementVisible(targetHit)) return targetHit;
        }

        const activeHit = findEditorFromNode(document.activeElement);
        if (activeHit && isElementVisible(activeHit)) return activeHit;

        for (const sel of EDITOR_SELECTORS) {
            const candidates = document.querySelectorAll(sel);
            for (let i = candidates.length - 1; i >= 0; i--) {
                if (isElementVisible(candidates[i])) return candidates[i];
            }
        }
        return null;
    }

    function getRichTextareaHost(editor) {
        if (editor) {
            const host = editor.closest('rich-textarea');
            if (host) return host;
        }
        return (
            document.querySelector('rich-textarea[aria-expanded="true"]') ||
            document.querySelector('rich-textarea')
        );
    }

    function getVisibleOverlayPanes() {
        const panes = document.querySelectorAll('.cdk-overlay-container .cdk-overlay-pane');
        const list = [];
        for (const pane of panes) {
            if (isElementVisible(pane)) list.push(pane);
        }
        return list;
    }

    function getActiveMentionPanel(editor, preExistingPanes) {
        const host = getRichTextareaHost(editor);
        if (host) {
            const owns = (host.getAttribute('aria-owns') || '').trim();
            if (owns) {
                for (const id of owns.split(/\s+/)) {
                    const ownedEl = document.getElementById(id);
                    if (isElementVisible(ownedEl)) return ownedEl;
                }
            }
        }

        const knownIds = ['at-mentions-v2-panel'];
        for (const id of knownIds) {
            const panel = document.getElementById(id);
            if (isElementVisible(panel)) return panel;
        }

        const namedPanels = document.querySelectorAll(
            '.at-mentions-menu-redesign-panel, .at-mentions-v2-panel, [class*="at-mentions"][class*="panel"]'
        );
        for (const el of namedPanels) {
            if (isElementVisible(el)) return el;
        }

        const panes = getVisibleOverlayPanes();
        for (const pane of panes) {
            const isNew = !preExistingPanes || !preExistingPanes.has(pane);
            const hostExpanded = host && host.getAttribute('aria-expanded') === 'true';
            if (isNew || hostExpanded) {
                if (
                    pane.querySelector(
                        '.at-mentions-v2-panel, .at-mentions-v2-ineligible-disclaimer, [role="option"], [role="menuitem"], [role="listbox"], [role="menu"]'
                    )
                ) {
                    return pane;
                }
            }
        }
        return null;
    }

    function parsePromptSegments(rawText) {
        const text = String(rawText || '').replace(/\r\n?/g, '\n');
        const segments = [];
        let lastIndex = 0;
        let skillCount = 0;

        SKILL_TOKEN_REGEX.lastIndex = 0;
        let match;
        while ((match = SKILL_TOKEN_REGEX.exec(text)) !== null) {
            const fullMatch = match[0];
            const skillName = match[1];
            const matchIndex = match.index;

            if (matchIndex > lastIndex) {
                segments.push({ type: 'text', value: text.slice(lastIndex, matchIndex) });
            }
            segments.push({ type: 'skill', name: skillName, raw: fullMatch });
            skillCount++;
            lastIndex = matchIndex + fullMatch.length;
        }

        if (lastIndex < text.length) {
            segments.push({ type: 'text', value: text.slice(lastIndex) });
        }

        return { segments, skillCount };
    }

    function focusEditor(editor) {
        if (!editor) return;
        if (document.activeElement !== editor) {
            editor.focus({ preventScroll: true });
        }
        const sel = window.getSelection();
        if (!sel || sel.rangeCount === 0 || !editor.contains(sel.anchorNode)) {
            const range = document.createRange();
            range.selectNodeContents(editor);
            range.collapse(false);
            if (sel) {
                sel.removeAllRanges();
                sel.addRange(range);
            }
        }
    }

    function getCharBeforeCaret(editor) {
        const sel = window.getSelection();
        if (!sel || sel.rangeCount === 0 || !editor.contains(sel.anchorNode)) return '';
        const node = sel.anchorNode;
        const offset = sel.anchorOffset;
        if (node.nodeType === 3) {
            if (offset > 0) return node.textContent.charAt(offset - 1);
            const prev = node.previousSibling;
            if (prev && prev.textContent) {
                return prev.textContent.charAt(prev.textContent.length - 1);
            }
            return '';
        }
        if (node.nodeType === 1 && offset > 0) {
            const prevChild = node.childNodes[offset - 1];
            if (prevChild && prevChild.textContent) {
                return prevChild.textContent.charAt(prevChild.textContent.length - 1);
            }
        }
        return '';
    }

    function insertTextFallback(editor, text) {
        const sel = window.getSelection();
        if (!sel || sel.rangeCount === 0 || !editor.contains(sel.anchorNode)) {
            focusEditor(editor);
        }
        const activeSel = window.getSelection();
        if (!activeSel || activeSel.rangeCount === 0) return false;

        try {
            editor.dispatchEvent(
                new InputEvent('beforeinput', {
                    bubbles: true,
                    cancelable: true,
                    inputType: 'insertText',
                    data: text
                })
            );
        } catch (_) {}

        const range = activeSel.getRangeAt(0);
        range.deleteContents();
        const textNode = document.createTextNode(text);
        range.insertNode(textNode);
        range.setStartAfter(textNode);
        range.collapse(true);
        activeSel.removeAllRanges();
        activeSel.addRange(range);

        try {
            editor.dispatchEvent(
                new InputEvent('input', {
                    bubbles: true,
                    cancelable: false,
                    inputType: 'insertText',
                    data: text
                })
            );
        } catch (_) {
            editor.dispatchEvent(new Event('input', { bubbles: true }));
        }
        return true;
    }

    function insertTextAtCaret(editor, text) {
        if (!text) return true;
        focusEditor(editor);
        const beforeText = editor.textContent || '';
        let ok = false;
        try {
            ok = document.execCommand('insertText', false, text);
        } catch (_) {
            ok = false;
        }
        const afterText = editor.textContent || '';
        if (ok && (afterText !== beforeText || /^\s+$/.test(text))) {
            return true;
        }
        return insertTextFallback(editor, text);
    }

    function dispatchKey(target, type, opts) {
        try {
            const ev = new KeyboardEvent(type, Object.assign({ bubbles: true, cancelable: true }, opts));
            target.dispatchEvent(ev);
        } catch (_) {}
    }

    function triggerAtChar(editor) {
        focusEditor(editor);
        dispatchKey(editor, 'keydown', { key: '@', code: 'Digit2', shiftKey: true, keyCode: 50, which: 50 });
        insertTextAtCaret(editor, '@');
        dispatchKey(editor, 'keyup', { key: '@', code: 'Digit2', shiftKey: true, keyCode: 50, which: 50 });
    }

    function triggerSkillQuery(editor, skillName) {
        focusEditor(editor);
        insertTextAtCaret(editor, skillName);
        const lastChar = skillName.charAt(skillName.length - 1) || 'a';
        dispatchKey(editor, 'keyup', { key: lastChar });
    }

    function waitForCondition(checkFn, timeoutMs, observeTarget) {
        return new Promise((resolve) => {
            const immediate = checkFn();
            if (immediate) {
                resolve(immediate);
                return;
            }

            let finished = false;
            let observer = null;
            let intervalId = null;
            let timerId = null;

            const done = (val) => {
                if (finished) return;
                finished = true;
                if (observer) observer.disconnect();
                if (intervalId) clearInterval(intervalId);
                if (timerId) clearTimeout(timerId);
                resolve(val);
            };

            const evaluate = () => {
                try {
                    const res = checkFn();
                    if (res) done(res);
                } catch (_) {}
            };

            try {
                observer = new MutationObserver(evaluate);
                observer.observe(observeTarget || document.body, {
                    childList: true,
                    subtree: true,
                    attributes: true,
                    attributeFilter: ['aria-expanded', 'aria-owns', 'aria-activedescendant', 'class', 'style']
                });
            } catch (_) {}

            intervalId = setInterval(evaluate, TIMING.pollIntervalMs);
            timerId = setTimeout(() => done(null), timeoutMs);
        });
    }

    function normalizeText(str) {
        return String(str || '').replace(/\s+/g, ' ').trim().toLowerCase();
    }

    function stripAtPrefix(str) {
        return str.startsWith('@') ? str.slice(1) : str;
    }

    function normalizeRelaxed(str) {
        return stripAtPrefix(normalizeText(str)).replace(/[-_]+/g, ' ').replace(/\s+/g, ' ').trim();
    }

    function isExcludedOption(el) {
        for (const sel of EXCLUDED_OPTION_SELECTORS) {
            try {
                if (el.matches(sel) || el.closest(sel)) return true;
            } catch (_) {}
        }
        return false;
    }

    function collectCandidateElements(panel) {
        // Đường nhanh khớp trực tiếp cấu trúc nút thật của Gemini (#at-mentions-v2-panel)
        const fastButtons = Array.from(
            panel.querySelectorAll('button.at-mentions-v2-item, button[role="menuitem"]')
        ).filter((el) => isElementVisible(el) && !isExcludedOption(el));
        if (fastButtons.length > 0) return fastButtons;

        const seen = new Set();
        const result = [];

        const addUnique = (el) => {
            if (!el || seen.has(el)) return;
            if (!isElementVisible(el) || isExcludedOption(el)) return;
            seen.add(el);
            result.push(el);
        };

        for (const el of panel.querySelectorAll(PRIMARY_OPTION_SELECTOR)) {
            addUnique(el);
        }

        const customNodes = panel.querySelectorAll(
            '[jsaction], [class*="item"], [class*="option"], [class*="skill"], [class*="mention"], div, span'
        );
        for (const el of customNodes) {
            if (seen.has(el) || !isElementVisible(el) || isExcludedOption(el)) continue;
            const rect = el.getBoundingClientRect();
            if (rect.height < 14 || rect.height > 120) continue;
            const style = window.getComputedStyle(el);
            if (style.overflowY === 'auto' || style.overflowY === 'scroll') continue;
            const hasText = normalizeText(el.textContent).length > 0;
            if (hasText && (style.cursor === 'pointer' || el.hasAttribute('jsaction') || el.children.length <= 4)) {
                addUnique(el);
            }
        }
        return result;
    }

    function getCandidateLabels(el) {
        const labels = [];
        const itemKey = el.getAttribute('data-item-key');
        if (itemKey && itemKey.includes('::')) {
            const keyName = itemKey.slice(itemKey.lastIndexOf('::') + 2).trim();
            if (keyName) labels.push({ text: keyName, primary: true });
        }

        const geminiTitles = el.querySelectorAll('.at-mentions-v2-item-title');
        for (const n of geminiTitles) {
            const t = (n.textContent || '').trim();
            if (t) labels.push({ text: t, primary: true });
        }

        const aria = el.getAttribute('aria-label');
        if (aria && aria.trim()) {
            const trimmedAria = aria.trim();
            const commaIdx = trimmedAria.indexOf(',');
            if (commaIdx > 0) {
                labels.push({ text: trimmedAria.slice(0, commaIdx).trim(), primary: true });
            }
            labels.push({ text: trimmedAria, primary: false });
        }

        const titleNodes = el.querySelectorAll('[class*="title"]:not(.at-mentions-v2-item-subtitle), [class*="name"], [class*="label"], strong, b');
        for (const n of titleNodes) {
            if (n.closest && n.closest('mat-icon, .at-mentions-v2-item-subtitle')) continue;
            const t = (n.textContent || '').trim();
            if (t && t.length <= 120) labels.push({ text: t, primary: true });
        }

        const rawText = (el.innerText || el.textContent || '').trim();
        if (rawText) {
            const lines = rawText.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
            if (lines[0]) labels.push({ text: lines[0], primary: true });
            labels.push({ text: rawText, primary: false });
        }
        return labels;
    }

    function scoreOptionElement(el, skillName) {
        const rect = el.getBoundingClientRect();
        if (rect.height > 170) return -1;

        const targetRaw = normalizeText(skillName);
        const targetNoAt = stripAtPrefix(targetRaw);
        const targetRelaxed = normalizeRelaxed(skillName);
        if (!targetNoAt) return -1;

        const labels = getCandidateLabels(el);
        let best = -1;

        for (let i = 0; i < labels.length; i++) {
            const candRaw = normalizeText(labels[i].text);
            const candNoAt = stripAtPrefix(candRaw);
            const candRelaxed = normalizeRelaxed(candRaw);
            if (!candNoAt) continue;

            const isPrimaryLabel = labels[i].primary;
            let score = 0;

            if (candNoAt === targetNoAt) {
                score = isPrimaryLabel ? 100 : 88;
            } else if (candRelaxed === targetRelaxed) {
                score = isPrimaryLabel ? 95 : 84;
            } else if (
                candNoAt.startsWith(targetNoAt + ' ') ||
                candNoAt.startsWith(targetNoAt + '-') ||
                candNoAt.startsWith(targetNoAt + '_')
            ) {
                score = isPrimaryLabel ? 78 : 65;
            } else if (candNoAt.startsWith(targetNoAt)) {
                score = isPrimaryLabel ? 64 : 52;
            } else if (candRaw.includes('@' + targetNoAt)) {
                score = 50;
            } else if (targetNoAt.length >= 2) {
                const tokens = candRelaxed.split(/\s+/);
                if (tokens.includes(targetRelaxed)) {
                    score = 46;
                } else if (isPrimaryLabel && candNoAt.includes(targetNoAt)) {
                    score = 38;
                } else if (candNoAt.includes(targetNoAt)) {
                    score = 24;
                }
            }

            if (score > best) best = score;
        }

        if (best < 36) return -1;

        const isActive =
            el.getAttribute('aria-selected') === 'true' ||
            el.classList.contains('active') ||
            el.classList.contains('selected') ||
            el.classList.contains('mdc-list-item--selected');
        if (isActive) best += 1.5;

        // Ưu tiên node có ngữ nghĩa bấm thực sự (button / role=option / mat-option / div container bấm được)
        let interactiveBonus = 0;
        if (
            el.matches(
                'button, [role="option"], [role="menuitem"], [role="listitem"], mat-option, mat-list-item, [tabindex], a[href], li'
            )
        ) {
            interactiveBonus = 6;
        } else if (
            el.hasAttribute('jsaction') ||
            (el.tagName === 'DIV' && el.children.length > 0 && window.getComputedStyle(el).cursor === 'pointer')
        ) {
            interactiveBonus = 3;
        }

        const compactnessBonus = Math.max(0, 0.3 - rect.height / 1000);
        return best + interactiveBonus + compactnessBonus;
    }

    function evaluateMentionPanel(editor, preExistingPanes, skillName) {
        const panel = getActiveMentionPanel(editor, preExistingPanes);
        if (!panel) return { status: 'closed' };

        const options = collectCandidateElements(panel);
        if (options.length === 0) {
            const disclaimer = panel.querySelector('.at-mentions-v2-ineligible-disclaimer');
            if (disclaimer && isElementVisible(disclaimer)) {
                return { status: 'ineligible', panel };
            }
            return { status: 'loading', panel };
        }

        let topItem = null;
        let topScore = -1;
        for (const el of options) {
            const sc = scoreOptionElement(el, skillName);
            if (sc > topScore) {
                topScore = sc;
                topItem = el;
            }
        }

        if (topItem && topScore >= 36) {
            return { status: 'matched', panel, el: topItem, score: topScore };
        }
        return { status: 'no_match_yet', panel, optionCount: options.length };
    }

    function clickElement(el) {
        if (!el) return;
        const evOpts = { bubbles: true, cancelable: true, button: 0 };
        for (const type of ['pointerdown', 'mousedown']) {
            try {
                el.dispatchEvent(
                    type.startsWith('pointer') ? new PointerEvent(type, evOpts) : new MouseEvent(type, evOpts)
                );
            } catch (_) {}
        }
        for (const type of ['pointerup', 'mouseup']) {
            try {
                el.dispatchEvent(
                    type.startsWith('pointer') ? new PointerEvent(type, evOpts) : new MouseEvent(type, evOpts)
                );
            } catch (_) {}
        }
        try {
            if (typeof el.click === 'function') {
                el.click();
            } else {
                el.dispatchEvent(new MouseEvent('click', evOpts));
            }
        } catch (_) {}
    }

    function pressEnterInEditor(editor) {
        focusEditor(editor);
        const opts = { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true, cancelable: true };
        dispatchKey(editor, 'keydown', opts);
        dispatchKey(editor, 'keypress', opts);
        dispatchKey(editor, 'keyup', opts);
    }

    async function processAutoSkillPaste(editor, segments, skillCount) {
        if (STATE.isProcessing) return;
        STATE.isProcessing = true;
        if (uiRefs.toggleBadge) uiRefs.toggleBadge.textContent = '⏳ P_Skill';

        let taggedCount = 0;
        let fallbackCount = 0;
        let justTaggedSkill = false;

        try {
            for (let i = 0; i < segments.length; i++) {
                const seg = segments[i];

                if (seg.type === 'text') {
                    let value = seg.value;
                    if (justTaggedSkill && value.length > 0) {
                        const charBefore = getCharBeforeCaret(editor);
                        if (value.startsWith(' ') && /[\s\u00A0]/.test(charBefore)) {
                            value = value.slice(1);
                        } else if (
                            !/^[\s\u00A0.,;:!?)\]}]/.test(value) &&
                            charBefore &&
                            !/[\s\u00A0]/.test(charBefore)
                        ) {
                            value = ' ' + value;
                        }
                    }
                    if (value) {
                        insertTextAtCaret(editor, value);
                    }
                    justTaggedSkill = false;
                    continue;
                }

                // seg.type === 'skill'
                const preExistingPanes = new Set(getVisibleOverlayPanes());
                triggerAtChar(editor);

                const openedPanel = await waitForCondition(
                    () => getActiveMentionPanel(editor, preExistingPanes),
                    TIMING.menuOpenTimeoutMs,
                    document.body
                );

                if (!openedPanel) {
                    insertTextAtCaret(editor, seg.name);
                    fallbackCount++;
                    justTaggedSkill = false;
                    continue;
                }

                const initialCheck = evaluateMentionPanel(editor, preExistingPanes, seg.name);
                if (initialCheck.status === 'ineligible') {
                    insertTextAtCaret(editor, seg.name);
                    fallbackCount++;
                    justTaggedSkill = false;
                    continue;
                }

                let result = null;
                if (initialCheck.status === 'matched' && initialCheck.score >= 94) {
                    // Đã thấy khớp chính xác ngay khi gõ '@' -> bấm luôn không cần gõ thêm tên skill!
                    result = initialCheck;
                } else {
                    triggerSkillQuery(editor, seg.name);

                    result = await waitForCondition(() => {
                        const evalRes = evaluateMentionPanel(editor, preExistingPanes, seg.name);
                        if (evalRes.status === 'closed' || evalRes.status === 'ineligible' || evalRes.status === 'matched') {
                            return evalRes;
                        }
                        return null;
                    }, TIMING.itemFindTimeoutMs, document.body);

                    // Nếu mới khớp một phần (< 88), đợi thêm thật ngắn xem danh sách lọc có ra item khớp chính xác hơn không
                    if (result && result.status === 'matched' && result.score < 88) {
                        await sleep(TIMING.partialSettleWaitMs);
                        const refined = evaluateMentionPanel(editor, preExistingPanes, seg.name);
                        if (refined.status === 'matched' || refined.status === 'closed' || refined.status === 'ineligible') {
                            result = refined;
                        }
                    }
                }

                if (!result || result.status !== 'matched') {
                    if (getActiveMentionPanel(editor, preExistingPanes)) {
                        dispatchKey(editor, 'keydown', { key: 'Escape', code: 'Escape', keyCode: 27, which: 27 });
                        dispatchKey(editor, 'keyup', { key: 'Escape', code: 'Escape', keyCode: 27, which: 27 });
                    }
                    fallbackCount++;
                    justTaggedSkill = false;
                    continue;
                }

                clickElement(result.el);

                let closed = await waitForCondition(
                    () => !getActiveMentionPanel(editor, preExistingPanes),
                    TIMING.menuCloseTimeoutMs,
                    document.body
                );

                if (!closed) {
                    pressEnterInEditor(editor);
                    closed = await waitForCondition(
                        () => !getActiveMentionPanel(editor, preExistingPanes),
                        TIMING.enterCloseTimeoutMs,
                        document.body
                    );
                }

                if (closed) {
                    taggedCount++;
                    justTaggedSkill = true;
                    if (TIMING.postChipWaitMs > 0) {
                        await sleep(TIMING.postChipWaitMs);
                    }
                } else {
                    fallbackCount++;
                    justTaggedSkill = false;
                }
            }

            if (fallbackCount === 0) {
                updateStatus('Đã tag ' + taggedCount + '/' + skillCount);
            } else {
                updateStatus('Tag ' + taggedCount + '/' + skillCount + ' (text: ' + fallbackCount + ')');
            }
        } catch (err) {
            updateStatus('Lỗi: ' + (err && err.message ? err.message : 'không xác định'));
        } finally {
            STATE.isProcessing = false;
            renderWidget();
        }
    }

    function handlePaste(event) {
        if (!STATE.enabled || STATE.isProcessing) return;

        const editor = findGeminiEditor(event);
        if (!editor) return;

        const clipboard = event.clipboardData || window.clipboardData;
        if (!clipboard) return;

        const plainText = clipboard.getData('text/plain');
        if (!plainText || !plainText.includes('@')) return;

        const parsed = parsePromptSegments(plainText);
        if (parsed.skillCount === 0) return;

        event.preventDefault();
        event.stopImmediatePropagation();

        processAutoSkillPaste(editor, parsed.segments, parsed.skillCount);
    }

    document.addEventListener('paste', handlePaste, true);

    // ================= DOM DIAGNOSTIC SCANNER (Trusted-Types Safe) =================
    function describeElement(el) {
        if (!el || el.nodeType !== 1) return '';
        const tag = el.tagName.toLowerCase();
        const id = el.id ? '#' + el.id : '';
        const cls =
            typeof el.className === 'string' && el.className.trim()
                ? '.' + el.className.trim().split(/\s+/).slice(0, 8).join('.')
                : '';
        const attrs = [];
        for (const name of el.getAttributeNames ? el.getAttributeNames() : []) {
            if (name === 'id' || name === 'class' || name === 'style' || name.startsWith('_ngcontent')) continue;
            const val = el.getAttribute(name);
            if (val !== null) attrs.push(name + '="' + val.slice(0, 80) + '"');
        }
        return '<' + tag + id + cls + (attrs.length ? ' ' + attrs.join(' ') : '') + '>';
    }

    function dumpSubtree(el, depth, maxDepth, lines, maxLines) {
        const limit = maxLines || 240;
        if (!el || el.nodeType !== 1 || depth > maxDepth || lines.length >= limit) return;
        const indent = '  '.repeat(depth);
        let textPreview = '';
        if (el.children.length === 0) {
            const txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
            if (txt) textPreview = ' -> "' + txt.slice(0, 60) + '"';
        }
        lines.push(indent + describeElement(el) + textPreview);
        for (const child of el.children) {
            if (lines.length >= limit) break;
            dumpSubtree(child, depth + 1, maxDepth, lines, limit);
        }
    }

    function copyTextSafe(str) {
        try {
            if (typeof GM_setClipboard === 'function') {
                GM_setClipboard(str, 'text');
                return Promise.resolve(true);
            }
        } catch (_) {}
        if (navigator.clipboard && navigator.clipboard.writeText) {
            return navigator.clipboard.writeText(str).then(() => true).catch(() => false);
        }
        return Promise.resolve(false);
    }

    async function scanAndCopyDom() {
        const lines = [];
        lines.push('=== GEMINI P_SKILL DOM SNAPSHOT ===');
        lines.push('URL: ' + location.href);

        const editor = findGeminiEditor(null);
        const host = getRichTextareaHost(editor);
        lines.push('\n[1] EDITOR:');
        if (editor) {
            let cur = editor;
            for (let i = 0; i < 5 && cur; i++) {
                lines.push('  L' + i + ': ' + describeElement(cur));
                cur = cur.parentElement;
            }
            lines.push('\n[1B] EDITOR CHILDREN (chip/tag dang co):');
            if (editor.children.length === 0) {
                lines.push('  (Trong)');
            } else {
                for (const child of editor.children) {
                    dumpSubtree(child, 1, 5, lines, 240);
                }
            }
        } else {
            lines.push('  (Khong tim thay o nhap Gemini)');
        }

        const directPanelIds = new Set(['at-mentions-v2-panel']);
        if (host) {
            const owns = (host.getAttribute('aria-owns') || '').trim();
            if (owns) owns.split(/\s+/).forEach((id) => id && directPanelIds.add(id));
        }

        const directPanels = [];
        for (const id of directPanelIds) {
            const el = document.getElementById(id);
            if (el) directPanels.push(el);
        }

        lines.push('\n[2A] MENTION PANEL BY ID (' + directPanels.length + '):');
        if (directPanels.length === 0) {
            lines.push('  (Khong co #at-mentions-v2-panel trong DOM)');
        } else {
            for (const dp of directPanels) {
                lines.push('  visible=' + isElementVisible(dp) + ' ' + describeElement(dp));
                dumpSubtree(dp, 1, 7, lines, 240);
            }
        }

        const allPanes = Array.from(document.querySelectorAll('.cdk-overlay-container .cdk-overlay-pane'));
        lines.push('\n[2B] OVERLAY PANES (' + allPanes.length + '):');
        if (allPanes.length === 0) {
            lines.push('  (Khong co .cdk-overlay-pane)');
        } else {
            allPanes.forEach((pane, idx) => {
                lines.push('--- Pane #' + idx + ' (visible=' + isElementVisible(pane) + ') ---');
                dumpSubtree(pane, 0, 7, lines, 240);
            });
        }

        const report = lines.join('\n');
        const copied = await copyTextSafe(report);
        const foundCount = Math.max(directPanels.length, allPanes.filter(isElementVisible).length);
        if (copied) {
            updateStatus(foundCount > 0 ? 'Đã copy DOM @ (' + foundCount + ')' : 'Đã copy DOM (chưa mở @)');
        } else {
            updateStatus('Quét xong (xem Console)');
            console.log(report);
        }
        renderWidget();
    }

    // ================= FLOATING UI (100% Trusted-Types Safe, NO innerHTML) =================
    const uiRefs = {};

    function applyStyle(el, styles) {
        Object.assign(el.style, styles);
        return el;
    }

    function updateStatus(msg) {
        STATE.lastStatus = msg;
        if (uiRefs.statusText) {
            uiRefs.statusText.textContent = msg;
        }
    }

    function renderWidget() {
        if (!uiRefs.root) return;

        uiRefs.toggleBadge.textContent = STATE.isProcessing ? '⏳ P_Skill' : 'P_Skill';
        uiRefs.toggleBadge.title = STATE.enabled
            ? 'P_Skill: Đang BẬT (bấm để tắt)'
            : 'P_Skill: Đang TẮT (bấm để bật)';
        applyStyle(uiRefs.toggleBadge, {
            backgroundColor: STATE.enabled ? '#0b57d0' : '#444746',
            color: '#ffffff'
        });

        uiRefs.expandBtn.textContent = STATE.collapsed ? '▲' : '▼';
        uiRefs.body.style.display = STATE.collapsed ? 'none' : 'flex';
        uiRefs.statusText.textContent = STATE.lastStatus;
    }

    function buildWidget() {
        if (document.getElementById('gemini-autoskill-widget')) return;
        const mountPoint = document.body || document.documentElement;
        if (!mountPoint) return;

        const root = document.createElement('div');
        root.id = 'gemini-autoskill-widget';
        applyStyle(root, {
            position: 'fixed',
            right: '16px',
            bottom: '16px',
            zIndex: '2147483647',
            fontFamily: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
            fontSize: '12px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-end',
            gap: '6px',
            pointerEvents: 'auto'
        });

        const body = document.createElement('div');
        applyStyle(body, {
            display: 'none',
            flexDirection: 'column',
            gap: '6px',
            minWidth: '132px',
            padding: '8px',
            borderRadius: '10px',
            backgroundColor: '#ffffff',
            color: '#1f1f1f',
            border: '1px solid #dadce0',
            boxShadow: '0 4px 14px rgba(0, 0, 0, 0.16)'
        });

        let lastPointerScanAt = 0;
        const triggerScanSafe = () => {
            const now = Date.now();
            if (now - lastPointerScanAt < 300) return;
            lastPointerScanAt = now;
            scanAndCopyDom();
        };

        const scanBtn = document.createElement('button');
        scanBtn.type = 'button';
        scanBtn.textContent = '🔍 Quét DOM';
        applyStyle(scanBtn, {
            padding: '6px 10px',
            borderRadius: '8px',
            border: '1px solid #dadce0',
            backgroundColor: '#ffffff',
            color: '#1f1f1f',
            cursor: 'pointer',
            fontSize: '11px',
            fontWeight: '600',
            whiteSpace: 'nowrap'
        });
        scanBtn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            triggerScanSafe();
        });

        const statusText = document.createElement('div');
        applyStyle(statusText, {
            fontSize: '10px',
            color: '#5f6368',
            textAlign: 'center',
            wordBreak: 'break-word'
        });
        statusText.textContent = STATE.lastStatus;

        body.appendChild(scanBtn);
        body.appendChild(statusText);

        const pillBar = document.createElement('div');
        applyStyle(pillBar, {
            display: 'flex',
            alignItems: 'center',
            borderRadius: '999px',
            overflow: 'hidden',
            boxShadow: '0 2px 10px rgba(0, 0, 0, 0.2)',
            border: '1px solid rgba(255, 255, 255, 0.2)'
        });

        const toggleBadge = document.createElement('button');
        toggleBadge.type = 'button';
        applyStyle(toggleBadge, {
            border: 'none',
            padding: '5px 10px',
            cursor: 'pointer',
            fontSize: '11px',
            fontWeight: '600',
            lineHeight: '1.2'
        });
        toggleBadge.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            STATE.enabled = !STATE.enabled;
            saveBool(STORAGE_ENABLED, STATE.enabled);
            updateStatus(STATE.enabled ? 'Đang BẬT' : 'Đang TẮT');
            renderWidget();
        });

        const expandBtn = document.createElement('button');
        expandBtn.type = 'button';
        applyStyle(expandBtn, {
            border: 'none',
            borderLeft: '1px solid rgba(255, 255, 255, 0.25)',
            padding: '5px 7px',
            backgroundColor: '#303134',
            color: '#ffffff',
            cursor: 'pointer',
            fontSize: '10px',
            lineHeight: '1.2'
        });
        expandBtn.title = 'Mở / thu gọn Quét DOM';
        expandBtn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            STATE.collapsed = !STATE.collapsed;
            saveBool(STORAGE_COLLAPSED, STATE.collapsed);
            renderWidget();
        });

        // Chặn widget cướp focus khỏi ô chat (ngăn blur) và chặn Angular/CDK backdrop đóng popup @ khi bấm nút
        if (!window.__P_SKILL_CAPTURE_BOUND__) {
            window.__P_SKILL_CAPTURE_BOUND__ = true;
            const handleWidgetPointerGuard = (ev) => {
                if (!uiRefs.root || !ev.target || !uiRefs.root.contains(ev.target)) return;
                if (ev.type === 'pointerdown' || ev.type === 'mousedown') {
                    ev.preventDefault();
                    ev.stopImmediatePropagation();
                    if (uiRefs.scanBtn && (ev.target === uiRefs.scanBtn || uiRefs.scanBtn.contains(ev.target))) {
                        triggerScanSafe();
                    }
                } else if (ev.type === 'pointerup' || ev.type === 'mouseup') {
                    ev.stopImmediatePropagation();
                }
            };
            window.addEventListener('pointerdown', handleWidgetPointerGuard, true);
            window.addEventListener('mousedown', handleWidgetPointerGuard, true);
            window.addEventListener('pointerup', handleWidgetPointerGuard, true);
            window.addEventListener('mouseup', handleWidgetPointerGuard, true);
        }

        pillBar.appendChild(toggleBadge);
        pillBar.appendChild(expandBtn);
        root.appendChild(body);
        root.appendChild(pillBar);

        uiRefs.root = root;
        uiRefs.body = body;
        uiRefs.statusText = statusText;
        uiRefs.scanBtn = scanBtn;
        uiRefs.toggleBadge = toggleBadge;
        uiRefs.expandBtn = expandBtn;

        mountPoint.appendChild(root);
        renderWidget();
    }

    buildWidget();
    const uiKeepAlive = setInterval(() => {
        if (!document.getElementById('gemini-autoskill-widget')) {
            buildWidget();
        }
    }, 3000);
    window.addEventListener('beforeunload', () => clearInterval(uiKeepAlive));
})();

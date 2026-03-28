# Web Security & Performance Fixes

This document details the security vulnerabilities addressed and performance optimizations implemented in the SimpleChat frontend.

---

## 1. Security Vulnerabilities

### 1.1 Cross-Site Scripting (XSS)

**Problem:** LLMs can output literal HTML tags like `<script>` or event attributes like `onerror`. If inserted directly into `innerHTML`, the browser executes them immediately.

**Fix:** Implemented the "Escape-First" rule using the browser's `textContent` property.

```javascript
const escapeFirst = (text) => {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
};
```

This converts `<` into `&lt;`, rendering the code as "dead text" that is visible but non-executable.

**Implementation:** The `escapeFirst` function is used in `processContent()` before any HTML formatting is applied.

---

### 1.2 Terminal & Clipboard Poisoning

**Problem:** Attackers use "Invisible Characters" (Zero-Width Spaces) or "Backspaces" that stay in the clipboard when copying commands.

**Fix:** Strip all dangerous Unicode control characters at the beginning of the processing pipeline.

```javascript
const UNICODE_STRIP_REGEX = new RegExp(
    '[\u200b\u200c\u200d\u200e\u200f\ufeff\xad\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\x00-\x08\x0b\x0c\x0e-\x1f]',
    'g'
);

function sanitizeUnicode(text) {
    if (!text) return '';
    return text
        .replace(UNICODE_STRIP_REGEX, '')
        .replace(NBSP_REGEX, ' ');
}
```

**Characters Stripped:**
- Zero-width chars: `\u200B-\u200F`
- BOM: `\uFEFF`
- Soft hyphen: `\uAD`
- Control chars (excluding `\t\n\r`): `\x00-\x08\x0b\x0c\x0e-\x1f`

---

### 1.3 RTL (Right-to-Left) Overrides

**Problem:** Unicode Bidi override characters can flip text visually, making `malicious.sh.txt` appear as `txt.sh.malicious`.

**Fix:** Strip all Bidi override characters.

```javascript
// Part of the same UNICODE_STRIP_REGEX
\u202a-\u202e  // Bidi overrides
\u2066-\u2069  // Bidi isolates
```

---

### 1.4 DOM Flooding (UI Freezing)

**Problem:** LLMs can stream data faster than the browser can paint, causing layout thrash and freezing the tab.

**Fix:** Throttle DOM updates to 60 FPS using `requestAnimationFrame`.

```javascript
let pendingUpdate = null;
let frameRequested = false;

function throttleDomUpdate(fn) {
    pendingUpdate = fn;
    if (!frameRequested) {
        frameRequested = true;
        requestAnimationFrame(() => {
            frameRequested = false;
            if (pendingUpdate) {
                pendingUpdate();
                pendingUpdate = null;
            }
        });
    }
}

function flushDomUpdate() {
    if (pendingUpdate) {
        pendingUpdate();
        pendingUpdate = null;
    }
    frameRequested = false;
}
```

**Usage:** Streaming updates use `throttleDomUpdate()`, and the final update is flushed when the stream ends via `flushDomUpdate()`.

---

## 2. Logic & Processing

### 2.1 Clean-First Pipeline

The processing order is:
1. **Strip** → `sanitizeUnicode()` removes dangerous Unicode
2. **Escape** → `escapeFirst()` neutralizes HTML
3. **Format** → `processContent()` wraps code in `<pre><code>`

This ensures no malicious content can slip through the escaping step.

---

### 2.2 Backtick Toggle Logic

The triple backtick (` ``` `) acts as a toggle switch for "Code Mode".

**How it works:**

1. Split the text by ` ``` ` using regex: `/(```)/g`
2. Use a flag `inCode` to track whether we're inside a code block
3. Every time we encounter ` ``` `, toggle the flag
4. Odd positions (when `inCode` is true) are code; even positions are regular text

```javascript
const processContent = (text) => {
    if (!text) return '';
    
    const escaped = escapeFirst(text);
    const parts = escaped.split(/(```)/g);
    
    let result = '';
    let inCode = false;
    for (const part of parts) {
        if (part === '```') {
            if (inCode) {
                result += '</code></pre>```';
            } else {
                result += '```<pre><code>';
            }
            inCode = !inCode;
            continue;
        }
        if (inCode) {
            result += part;
        } else {
            result += part.replace(/`([^`]+)`/g, '<code>$1</code>');
        }
    }
    return result;
};
```

**Key points:**
- Backticks are placed **outside** the `<pre>` block so they appear in copied text
- The toggle ensures correct formatting even while streaming (odd number of backticks = still in code block)
- Inline code (` `code` `) is handled separately with `<code>` tags

---

### 2.3 The "No-Edit" Rule

Newlines are NOT converted to `<br>` tags via JavaScript. Instead, CSS handles the visual layout:

```css
.msg-content, .msg-section-content {
    white-space: pre-wrap;
    word-wrap: break-word;
}
```

This offloads the heavy lifting to the browser's optimized C++ rendering engine.

---

## 3. CSS Optimizations

### 3.1 Performance: `white-space: pre-wrap`

```css
.msg-content, .msg-section-content {
    white-space: pre-wrap;
    word-wrap: break-word;
}
```

Renders `\n` as line breaks and preserves multiple spaces without JavaScript string manipulation.

### 3.2 Safety: `unicode-bidi: isolate`

```css
#chat {
    unicode-bidi: isolate;
}
```

Acts as a secondary firewall - even if a Bidi override character slips through, it cannot affect text direction outside the message.

### 3.3 Rendering: `contain: content`

```css
.message {
    contain: content;
}
```

Tells the browser that internal layout won't affect other elements, dramatically speeding up paints during high-speed streaming.

### 3.4 Code Block Indentation

```css
.message pre {
    white-space: pre;
    overflow-x: auto;
}
```

Code blocks strictly preserve indentation without wrapping.

---

## 4. Summary of Characters

| Category | Unicode | Action |
|----------|---------|--------|
| Zero-width | `\u200B-\u200F` | Strip |
| BOM | `\uFEFF` | Strip |
| Soft hyphen | `\uAD` | Strip |
| Bidi overrides | `\u202A-\u202E` | Strip |
| Bidi isolates | `\u2066-\u2069` | Strip |
| Control chars | `\x00-\x08\x0b\x0c\x0e-\x1f` | Strip |
| Non-breaking space | `\u00A0` | Replace with space |
| Tab | `\t` | Preserve |
| Newline | `\n` | Preserve |
| Carriage return | `\r` | Preserve |

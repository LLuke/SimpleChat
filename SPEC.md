# SimpleChat Specification

## Project Overview
- **Project name**: SimpleChat
- **Type**: Web application (Python + minimal JS)
- **Core functionality**: Simple chat interface for OpenAI-compatible API
- **Target users**: Developers

## Configuration

### config.toml
All settings are configured in `config.toml`:

```toml
# Enable environment variable overrides for debugging/testing.
# Set to false in production to prevent unintended config changes.
[config]
environ_override = true

[simplechat]
api_base_url = "https://openrouter.ai/api/v1"
api_model = "openrouter/free"
api_key = "[NONE]"
request_timeout = 120

[logging]
log_dir = "logs"
log_file = "chat.log"
max_size_mb = 4

[server]
host = "0.0.0.0"
port = 5000
```

### Environment Variables
When `environ_override = true` (default), these env vars override config.toml values:

| Variable | Section | Default |
|----------|---------|---------|
| SIMPLECHAT_API_BASE_URL | simplechat | https://openrouter.ai/api/v1 |
| SIMPLECHAT_API_MODEL | simplechat | openrouter/free |
| SIMPLECHAT_API_KEY | simplechat | [NONE] |
| SIMPLECHAT_REQUEST_TIMEOUT | simplechat | 120 |
| LOGGING_LOG_DIR | logging | logs |
| LOGGING_LOG_FILE | logging | chat.log |
| LOGGING_MAX_SIZE_MB | logging | 4 |
| SERVER_HOST | server | 0.0.0.0 |
| SERVER_PORT | server | 5000 |

Set `environ_override = false` in config.toml to block all env var overrides.

## Timeout Settings

### Backend Timeout (`request_timeout`)
- **Default**: 120 seconds
- **Config**: `config.toml` -> `simplechat.request_timeout`
- **Env var**: `SIMPLECHAT_REQUEST_TIMEOUT`
- **Purpose**: Controls how long the backend waits for API responses

### Frontend Timeout
- **Default**: Matches backend timeout (loaded from `/config` endpoint)
- **Purpose**: Client-side timeout to prevent UI hangs if backend hangs
- When triggered, displays "Client timeout (Xs)" error in the UI

If the frontend timeout is shorter than backend, the frontend will abort the request first.

## Logging

### What is logged
All communication with the LLM API is logged to `logs/chat.log`:
- **Request**: URL, headers (API key redacted), payload
- **Response**: Status code, headers
- **Stream chunks**: Parsed JSON data and raw lines
- **Errors**: Connection errors, timeouts, HTTP errors
- **Completion**: Total chunks received

### Log Rotation
When the log file exceeds `max_size_mb` (default 4MB), it is automatically rotated:
- Rotated files are saved with timestamp suffix (e.g., `chat.log.1234567890`)
- New log entries continue in the original `chat.log` file

## UI/UX Specification

### Layout Structure
- Single page application
- Header: App title
- Chat area: Message history (scrollable)
- Input area: Text input + send button at bottom

### Visual Design
- **Color scheme**: Dark theme (VS Code-inspired)
  - Background: `#1e1e1e`
  - Surface: `#252526`
  - Primary accent: `#569cd6` (blue)
  - User message: `#264f78`
  - Assistant message: `#2d2d2d`
  - Text: `#d4d4d4`
  - Code blocks: `#1e1e1e` with `#3c3c3c` border
- **Typography**:
  - Font: `'JetBrains Mono', 'Fira Code', monospace`
  - Base size: 14px
- **Spacing**: 8px base unit
- **Effects**: Subtle message fade-in

### Components
- **Message bubbles**: Rounded corners, role-specific colors
- **Code blocks**: Syntax highlighting style, copy button
- **Input**: Textarea with auto-resize, send button
- **Loading indicator**: Simple pulsing dots

## Functionality Specification

### Core Features
1. Send messages to OpenAI-compatible API endpoint
2. Display streaming responses
3. Code block rendering with markdown-style formatting
4. Auto-scroll to latest message
5. Configurable API via config.toml or environment variables

### User Interactions
- Type message in input, press Enter or click Send
- Messages appear immediately, response streams in
- Clear chat button in header

### API Configuration
- Uses `config.toml` with environment variable overrides

## Technical Stack
- Backend: Flask + Flask-SSE for streaming
- Frontend: Vanilla HTML/CSS/JS (no frameworks)
- API: OpenAI-compatible `/v1/chat/completions`
- Config: TOML file with env var override support

## Acceptance Criteria
- [x] Chat loads and displays empty state
- [x] Can send messages and receive responses
- [x] Streaming works (response appears incrementally)
- [x] Code blocks render properly
- [x] Configurable via config.toml
- [x] Environment variables override config (when enabled)
- [x] No external JS dependencies (only vanilla JS)

## TODO

### Make supported_parameters editable
- [ ] Add UI to edit model parameters (temperature, max_tokens, etc.)
- [ ] Update app.py to send selected parameters with each request
- [ ] Store parameter preferences per-model or globally

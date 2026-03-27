# Coding Chat Interface Specification

## Project Overview
- **Project name**: CodeChat
- **Type**: Web application (Python + minimal JS)
- **Core functionality**: Simple chat interface for coding questions using OpenAI-compatible API
- **Target users**: Developers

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
5. Configurable API endpoint/model via environment variables

### User Interactions
- Type message in input, press Enter or click Send
- Messages appear immediately, response streams in
- Clear chat button in header

### API Configuration
- `API_BASE_URL`: Default `http://localhost:8000/v1`
- `API_MODEL`: Default `qwen2.5-coder-14b-instruct`
- `API_KEY`: Default `EMPTY` (for local models)

## Technical Stack
- Backend: Flask + Flask-SSE for streaming
- Frontend: Vanilla HTML/CSS/JS (no frameworks)
- API: OpenAI-compatible `/v1/chat/completions`

## Acceptance Criteria
- [ ] Chat loads and displays empty state
- [ ] Can send messages and receive responses
- [ ] Streaming works (response appears incrementally)
- [ ] Code blocks render properly
- [ ] Configurable via environment variables
- [ ] No external JS dependencies (only vanilla JS)

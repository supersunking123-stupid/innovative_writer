# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an AI-powered novel writing system called "Innovative Writer" (创新写作工具) that uses a dual-AI collaboration approach. It features an Editor AI and a Writer AI working together to create high-quality novel chapters through an iterative review process.

The system is built with Streamlit and supports multiple AI model providers (OpenAI, DeepSeek, Ollama, etc.) through OpenAI-compatible APIs.

## Development Commands

### Running the Application
```bash
streamlit run main.py
```

### Installing Dependencies
```bash
pip install -r requirements.txt
```

The virtual environment is located at `.venv/` and uses Python 3.12.

## Architecture

### Core Components

**Three-Agent System:**
1. **EditorAgent** (`ai_agents.py:188-373`) - Generates writing prompts, reviews content, provides feedback, and generates chapter summaries
2. **WriterAgent** (`ai_agents.py:375-473`) - Creates chapter content based on prompts and rewrites based on editor feedback
3. **AIAgent** (`ai_agents.py:7-186`) - Base class handling OpenAI API communication, conversation history, and streaming responses

### Key Workflow (`main.py:216-372`)

The `create_chapter()` function orchestrates the collaborative writing process:

1. **Chapter History Loading** - Retrieves summaries of previous chapters from `history.json`
2. **Prompt Generation** - Editor analyzes settings and generates detailed writing instructions for the writer
3. **Initial Draft** - Writer creates first draft, optionally referencing previous chapter's style from `chapter_N_final.txt`
4. **Iterative Review Loop** - Editor reviews content, writer revises based on feedback (max iterations configurable)
5. **Summary Generation** - Editor creates chapter summary, saved to `history.json` for future chapters

### Configuration System

**ConfigManager** (`config_manager.py`) - Manages multiple API configurations from `.key_env` file:
- Parses INI-format configuration with sections for different API providers
- Dynamically fetches available models from each API
- Fallback to preconfigured models if API doesn't support model listing

**UserSettings** (`user_settings.py`) - Persists user preferences in `.user_settings.json`:
- Model selections (editor/writer API and model names)
- Temperature settings for both agents
- Thinking mode settings for both agents (doubao-seed models only)
- Directory paths (settings directory, output directory)
- Chapter numbers and iteration limits

### File Structure

**Required Setting Files** (user-provided, configured via UI):
- `plot_outline.txt` - Story plot outline
- `characters.txt` - Character descriptions and settings
- `worldview.txt` - World-building and setting details
- `history.json` - Auto-generated chapter summaries for context continuity

**Output Files** (in configured output directory):
- `chapter_N_vM.txt` - Iteration versions (N=chapter number, M=iteration)
- `chapter_N_final.txt` - User-edited final versions for style reference

### Special Features

**Previous Chapter Style Matching** (`main.py:157-213`):
The system looks for `chapter_{N-1}_final.txt` first, falling back to the latest generated version. This content is passed to the writer to maintain consistent writing style across chapters.

**Streaming with Thinking Support** (`ai_agents.py:86-181`):
- Supports DeepSeek R1-style `<think>` tags for showing reasoning process
- Supports OpenAI o1-style `reasoning_content` field
- Real-time display in two separate Streamlit placeholders (thinking vs. content)
- Both EditorAgent and WriterAgent support streaming with thinking display

**Doubao-Seed Thinking Mode** (`ai_agents.py`):
- When model name starts with `doubao-seed`, a `thinking_mode` selector appears in the UI
- Four modes: `no-think`, `think-low`, `think-medium`, `think-high`
- Mapped to `reasoning_effort` values (`minimal`, `low`, `medium`, `high`) via `extra_body` parameter
- Settings persisted in `user_settings.json` as `editor_thinking_mode` / `writer_thinking_mode`

**Batch Chapter Creation** (`main.py:731-815`):
- Can generate multiple consecutive chapters in one session
- Optional conversation history clearing between chapters to prevent context confusion
- Progress tracking and statistics

## Important Implementation Details

### API Integration
- All APIs must be OpenAI-compatible (use OpenAI SDK)
- Client initialization is lazy (`_ensure_client()` in `ai_agents.py:43-50`)
- Client timeout is set to 600 seconds to support long reasoning model generations
- `max_tokens` is set to 8192 (doubao-seed model maximum)
- Conversation history is maintained per agent instance unless explicitly cleared

### Prompt Engineering
- User suggestions are passed to Editor only, not directly to Writer (`main.py:248-261`)
- Editor's system prompt emphasizes strictness: checking plot consistency, character behavior, world-building coherence (`ai_agents.py:193-204`)
- Writer's system prompt emphasizes adherence to settings and avoiding unauthorized content creation (`ai_agents.py:380-391`)

### Review Mechanism
The editor returns JSON-formatted reviews (`ai_agents.py:302-310`):
```json
{
  "approved": true/false,
  "feedback": "detailed review comments"
}
```
The code handles both JSON responses and fallback keyword detection if parsing fails.

### Chapter Summary System
- Summaries are 200-300 words, focusing on plot points and character actions
- Stored in `history.json` with structure: `{chapter_num: {chapter: N, summary: "..."}}`
- Previous chapter summaries are concatenated and passed to Editor for continuity
- Can be regenerated from final versions via UI button (`main.py:1182-1239`)

## Common Development Patterns

### Adding New Features to UI
The Streamlit app uses a tabbed interface (`main.py:616`):
- Tab 1: Main creation workflow
- Tab 2: Writer debugging mode (direct prompt testing)
- Tab 3: Chapter viewer with version management
- Tab 4: Usage instructions

Settings are in the sidebar (`main.py:380-614`) using `st.cache_resource` for config managers.

### Extending API Support
To add a new API provider, users only need to add a section to `.key_env`:
```ini
[NewProvider]
API_KEY=your-key
API_BASE=https://api.newprovider.com/v1
MODEL_NAME=default-model
```
The system automatically detects and loads it on restart.

### Error Handling
- File operations have try-catch with user-friendly error messages
- API calls return error strings prefixed with "错误:" on failure
- JSON parsing from editor reviews has fallback keyword detection

## Configuration File Format

The `.key_env` file uses INI format with required fields:
- `API_KEY` - Authentication key
- `API_BASE` - Base URL for API endpoint
- `MODEL_NAME` - (Optional) Default model identifier

## Testing Notes

- The "Writer Debug Mode" tab allows testing individual models and prompts without full chapter creation
- Useful for validating new API configurations or testing temperature effects
- Results are saved in session state with download capability
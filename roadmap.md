# Roadmap

Work stopped part-way because the workspace ran out of credits.

- [x] Design system (colours, fonts, light/dark tokens), language configuration, settings/theme storage
- [x] Backend (`backend/`): Speech-to-Text, translation and Text-to-Speech modules, the five services, FastAPI endpoints under `/api`, 77 passing unit tests (models replaced by stand-ins)
- [ ] Frontend pages: Dashboard, Speech-to-Text, Text-to-Speech, History, Settings, About, and the shared layout — not built yet; the home page is still the placeholder
- [ ] Frontend services (`src/services`, `src/types/api.ts`) still target the earlier `/api/v1` job design; rewrite them for `/api/stt/transcribe`, `/api/stt/languages`, `/api/tts/generate`, `/api/tts/languages`, `/api/health`, `/api/history`
- [ ] Run the backend with the real models (Faster-Whisper small, NLLB-200, MMS-TTS are downloaded in /tmp/venv + /tmp/hf if still present) and write `backend/tests/integration` against the live server: STT, TTS, translation, upload/download, invalid files, unsupported languages, large audio, concurrency
- [ ] Docs: `backend/README.md` (model setup, sample requests, performance notes), `backend/.env.example`, `scripts/download_models.py`, root run instructions, AGENTS.md rules
- [ ] Frontend tests for language filtering and accepted audio formats

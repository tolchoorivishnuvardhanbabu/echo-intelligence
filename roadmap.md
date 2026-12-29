# Roadmap


- [x] Design system (colours, fonts, light/dark tokens), language configuration, settings/theme storage
- [x] Backend (`backend/`): Speech-to-Text, translation and Text-to-Speech modules, the five services, FastAPI endpoints under `/api`, 77 passing unit tests (models replaced by stand-ins)
- [x] Frontend pages written: Dashboard, Speech-to-Text, Text-to-Speech, History, Settings, About, shared layout — NOT yet checked: read the build log, fix any type errors, then check each page in the browser (a stand-in server script was at /tmp/standin/serve.py)
- [x] Frontend services and types rewritten for `/api/stt/transcribe`, `/api/stt/languages`, `/api/tts/generate`, `/api/tts/languages`, `/api/health`, `/api/history`
- [x] Real-model run: `backend/tests/integration/test_live.py` passes 11/11 against a live server (Faster-Whisper small, NLLB-200, MMS-TTS, CPU)
- [x] Deployment files: `backend/Dockerfile`, root `Dockerfile` (web, node-server build verified), `docker-compose*.yml`, `.env.example` files, `deploy/`, `scripts/deploy_hf_space.py`, `backend/scripts/download_models.py`, request limit + optional Sentry in the server
- [ ] Deployment NOT done: Docker images never built (no Docker in the sandbox); backend not deployed anywhere (needs the user's Hugging Face account; Docker Spaces need a paid PRO plan); web app not published; after the backend has an address, set VITE_API_BASE_URL and CORS_ORIGINS
- [ ] Docs not written yet: root README, docs/DEPLOYMENT.md, docs/ENVIRONMENT.md, docs/API.md, docs/TROUBLESHOOTING.md, backend/README.md, AGENTS.md rules
- [x] Browser check against the supplied public speech server: automatic connection, real TTS generation, play/pause, MP3 download, upload, automatic language detection, STT, Hindi translation, text download and History loading passed; no browser runtime errors.
- [ ] Final audit: requirement traceability matrix with real test results, fix missing requirements
- [ ] Final deliverables: project report, architecture diagram, model descriptions, evaluation methodology, testing results, demo script, viva Q&A
- [ ] Frontend tests for language filtering and accepted audio formats

- [x] Single-link update: supplied public server configured in VITE_API_BASE_URL; missing configuration rejects requests with a clear error; desktop/mobile connection checks, live speech workflows and 15 regression tests passed. Republish the frontend to make this update available to published-site visitors.

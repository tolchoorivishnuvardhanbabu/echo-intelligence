# Echo Intelligence

## Automatic backend connection

The frontend connects automatically after opening. Visitors never enter an API URL in Settings; Settings provides a connection check, appearance and language defaults. Old browser-saved API URL overrides are ignored.

The application owner sets `VITE_API_BASE_URL` to the reachable FastAPI server origin **before building/deploying the frontend** (for example, `https://your-api-domain`). Rebuild and republish after changing it. The central client appends `/api`; an existing `/api` suffix is normalized. All speech, translation, language, history and download endpoints remain unchanged.

The current `.env` supplies `VITE_API_BASE_URL=https://atom-satisfaction-import-newspaper.trycloudflare.com`. This is a temporary tunnel: the owner must keep it running, and update the environment and republish if its address changes. Missing or invalid configuration produces a clear configuration error instead of contacting localhost or asking visitors for a URL. For local Docker development, explicitly use `VITE_API_BASE_URL=http://localhost:8000` from `.env.example`. Keep allowed frontend origins in the backend's existing `CORS_ORIGINS`; no duplicate CORS layer is added.


Act as a Senior Frontend Engineer and UI/UX Designer.

Build the complete frontend for my project:

AI-Based Speech Intelligence System.

TECHNOLOGY:
- React.js
- Vite
- TypeScript
- Tailwind CSS
- Framer Motion
- Lucide React

DESIGN REQUIREMENTS:

Create a modern, premium AI SaaS dashboard.

The design should have:
- Professional dark/light theme support.
- Modern typography.
- Smooth animations.
- Responsive layouts.
- Clean spacing.
- Rounded cards.
- Subtle gradients.
- Professional icons.
- Loading animations.
- Toast notifications.
- Accessible UI controls.

APPLICATION STRUCTURE:

1. Landing/Dashboard page.
2. Speech-to-Text page.
3. Text-to-Speech page.
4. History page.
5. Settings page.
6. About page.

MODULE 1: SPEECH-TO-TEXT

Create an interactive interface containing:

- Drag-and-drop audio upload.
- Browse files button.
- Support MP3, WAV, M4A, AAC and OGG.
- File name and file size display.
- Audio preview player.
- Output language dropdown.
- Automatic source-language detection indicator.
- Submit Audio button.
- Processing progress indicator.
- Generated transcription panel.
- Detected source-language information.
- Translation status.
- Copy transcription button.
- Download transcription as TXT.
- Clear/reset functionality.

MODULE 2: TEXT-TO-SPEECH

Create an interactive interface containing:

- Large text input area.
- Character counter.
- Language selection dropdown.
- Generate Speech button.
- Loading indicator.
- Generated audio player.
- Play/Pause functionality.
- Download generated audio button.
- Reset functionality.

LANGUAGE SUPPORT:

Create a centralized language configuration that can be shared across both modules.

Initially support English, Hindi, Telugu, Tamil, Kannada, Malayalam and other languages supported by the selected models.

Do not display unsupported languages as available options.

BACKEND INTEGRATION:

Connect the frontend to FastAPI through a centralized API service.

Create:
- api.ts
- sttService.ts
- ttsService.ts
- languageService.ts

Use proper loading, success and error states.

IMPORTANT:

- Do not create dummy API responses.
- Do not hardcode generated transcriptions.
- Do not use placeholder audio as real output.
- All buttons must perform their actual intended actions.
- Use reusable components.
- Maintain clean TypeScript types.
- Ensure mobile, tablet and desktop responsiveness.

Generate complete working source code with the folder structure, installation commands and execution instructions.

(Attached: the approved architecture document for this system, including the FastAPI endpoint design under /api/v1.)

This project was built with [Lovable](https://lovable.dev).

## Build with Lovable

Continue developing this project in the [Lovable editor](https://lovable.dev/projects/c524eade-f2b8-4adb-be96-483e3357c0a1).

- **Ship faster**: describe what you want to build and Lovable handles the code.
- **Stay in sync**: every change made in Lovable is committed straight to this repository.
- **Full ownership**: this code is yours. Push to `main` on GitHub and your changes sync back into Lovable, ready for your next prompt.

## Development

Prefer working locally? You need Node.js and npm — [install with nvm](https://github.com/nvm-sh/nvm#installing-and-updating).

```sh
git clone <this-repository-url>
cd <repository-name>
npm i
npm run dev
```

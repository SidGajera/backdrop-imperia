# Permanent Smoke Suite (PROMPT.md 1.29)

These tests protect core customer and admin workflows across every step and in CI.
Never delete or skip a test in this directory; fix root causes instead.

## Running locally
Make sure MySQL 8.4, FastAPI (`http://127.0.0.1:8000`), and Next.js (`http://localhost:3000`) are running.

```powershell
cd web
$env:PW_CHROME_EXECUTABLE="$env:LOCALAPPDATA\ms-playwright\chromium-1248\chrome-win64\chrome.exe"
$env:PLAYWRIGHT_BASE_URL="http://localhost:3000"
$env:API_PUBLIC_URL="http://localhost:8000"
npm run test:smoke
```

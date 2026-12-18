# Updating an already installed Institute ERP

1. Push this version to the same GitHub repo and branch the bench group uses.
2. Press: Bench Group -> Deploy (new build), then Site -> Update to the new bench. Press runs `bench migrate`, which loads the new hooks and rebuilds the assets.
3. Hard refresh (Ctrl+Shift+R) after the site comes back.

## What this version changes
- `/desk/institute-erp` and `/desk/institute-erp-home` forward at the server to the full-screen workspace `/institute-erp` (hooks.py `website_redirects`), and `desk_redirect.js` forwards the same routes from inside the desk. Clicking the desktop icon therefore lands in the prototype interface in the same tab.
- Users who hold only Institute roles (no System Manager) are always sent to `/institute-erp` and never see the standard desk. Users with System Manager still can open the desk for administration (users, roles, settings); the Institute workspace itself never shows desk screens.
- Navigation uses browser history: every module change is a history entry (`/institute-erp#/students`), the browser Back/Forward buttons work, there is a Back arrow in the top bar, and a link to any module or student opens it directly.
- The `/login` page gets the prototype's sign-in look (cosmetic only; Frappe's own login, 2FA and sessions are unchanged).
- Institute roles use `/institute-erp` as their home page.

## Not covered by this update
- The standard desk still exists for System Managers. To block it completely for everyone, create administrators as Institute Admin only and remove System Manager from day-to-day users.
- Login page styling was written without sight of the live page's markup; check it after deploy and send a screenshot if anything is off.

## Fix: "Unable to load the workspace - Invalid Request"
The page used to read its CSRF token from the HTML. If the page came from a cache, or the token was missing, the first API call was rejected with "Invalid Request". The workspace now fetches a fresh token from the signed-in session with a plain GET call (GET is never CSRF-checked) before any write, and retries once automatically if a call is rejected for a stale token.

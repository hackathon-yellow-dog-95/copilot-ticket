# Session JWT in an httpOnly cookie behind a same-origin proxy

The API issues its JWT as an `httpOnly`, `SameSite=Strict` cookie with an 8-hour expiry and no refresh token. It does not return the JWT as a bearer token for the frontend to store. nginx serves the frontend and reverse-proxies `/api` on the same origin, so the browser sends the cookie automatically, JavaScript can never read the token, and there is no CORS setup. Strict same-site cookies are our CSRF defence.

## Consequences

- Any future non-browser client, such as a CLI or mobile app, needs a separate authentication path. The API is not bearer-token-first.
- The frontend and API must stay on the same origin. Splitting them across domains means revisiting CSRF and cookie settings.
- Users sign in again after 8 hours. There is no silent refresh.

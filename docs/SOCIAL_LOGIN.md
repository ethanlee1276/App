# Optional account providers

Each provider appears independently on the web signup and login screens. The site still works with none configured. Register **web** clients with the production HTTPS origin in QB_SITE_URL. The exact callback URLs for the default origin are below.

| Provider | Authorized redirect URI | Private server configuration |
| --- | --- | --- |
| Google | https://qellysbook.com/api/account/social/google | QB_GOOGLE_CLIENT_ID and QB_GOOGLE_CLIENT_SECRET |
| Apple | https://qellysbook.com/api/account/social/apple | QB_APPLE_CLIENT_ID and QB_APPLE_CLIENT_SECRET |
| Discord | https://qellysbook.com/api/account/social/discord | QB_DISCORD_CLIENT_ID and QB_DISCORD_CLIENT_SECRET |

Use Google's Web application client with openid and email, Discord OAuth2 with identify and email, and an Apple Services ID linked to an app with Sign in with Apple. Register the web domain with Apple. For Apple, use the Services ID as the client ID and a signed, expiring Apple client secret. Keep the signing key private and rotate the secret before its expiration. Apple also requires PyJWT[crypto] 2.10.1 or later in the service's Python environment for ID token validation. Enable Apple private relay delivery for the site's email sender before testing resets.

Store values in the existing private systemd environment file, outside Git. Never put keys in chat, a URL, a test, or browser code. Restart the service in its deployment window. Check the providers list on /api/account/me while signed out over HTTPS. Exclude callback query strings from any proxy or analytics logs. Allow Apple's form POST to its callback.

## Verification before enabling for everyone

1. Run python3 tests/test_social_login.py and the browser suite with QB_BROWSER_TESTS=1. The automated tests use simulated provider responses and a temporary account database.
2. Use provider test users on a staging origin with matching redirect URLs. Check cancel, signup, skipping the profile, creating it later in Account, logout, returning login, referral credit, and password recovery. Check Apple relay mail. A password reset by verified email allows password-based actions such as account deletion.
3. A new account requires the 21+ and terms checkbox plus a verified email. Login alone never registers a new account. The provider's stable account ID identifies a returning user. An existing email is never silently linked to a new login method. Use the original sign-in method for those accounts.
4. Remove a provider's environment settings and restart to hide it. Keep an email recovery route available to its users. No manual database migration is needed.

# TrueWatch SAML 2.0 SSO Troubleshooting (Microsoft Entra ID)

Use this reference when diagnosing TrueWatch SAML 2.0 SSO login failures, verifying SAML configurations across regions, validating Microsoft Entra ID attribute mappings, or redacting SAML/OIDC secrets (`clientSecret`, `uploadData`).

## 1. Credential & SAML Metadata Redaction Guardrails

`GET /api/v1/sso/{sso_uuid}/get` returns `uploadData` (full IdP metadata XML containing `<X509Certificate>`) and, for OIDC, `config.clientSecret`.
- **Always** strip or redact `uploadData`, `clientSecret`, `secret`, `privateKey`, `cert`, `certificate`, `password`, `token`, `accessKey`, and `secretKey` in-memory before printing JSON.
- When inspecting SAML metadata XML (`uploadData`), extract only non-secret attributes (`entityID`, `Location`, `NameIDFormat`, `WantAuthnRequestsSigned`).
- To check signing certificate expiry, pipe the reconstructed PEM in-memory directly to `openssl x509 -noout -dates -subject -issuer` without printing the certificate body.

## 2. `/redirect_error` Message-to-Root-Cause Matrix

When SAML authentication fails, `https://<region>-auth.truewatch.com/redirect_error` renders `Authentication failed` followed by `<message> ( <dfTraceId> )`:

| `message` / `dfErrorCode` | Failure Stage | Typical Root Cause & Fix |
| :--- | :--- | :--- |
| `sso response body was not found` (`ft.NotFoundSAMLResponse`) | ACS Endpoint | Direct GET or empty POST to `/saml/assertion/{sso_uuid}` without a `SAMLResponse` form payload. |
| `SSO configuration was not found` (`ft.NotFoundSAML`) | Regional / ACS Routing | Wrong TrueWatch region (`auth.truewatch.com` routes to **`us1`**, not `ap1`/`eu1`), deleted SSO item, or `sso_uuid` mismatch in IdP Reply URL (ACS URL). |
| `SAML authentication failed` (`ft.AssertionSAMLError`) | XML / Signature Validation | Malformed `SAMLResponse`, expired/mismatched IdP signing certificate in `uploadData`, or wrong Entity ID. |
| `SSO account was not found` | Post-Signature Claim Extraction | Signature passed, but `config.claimMapping.email` did not match any attribute emitted in the SAML assertion (or `user.mail` is blank in IdP). Fix `claimMapping` or map to UPN (`name`). |
| `Email mismatch` (`ft.NotFoundSAMLEmail`) | Domain Access Control | Extracted email suffix does not match the allowed `emails` (`emailDomains`) configured on the SSO provider. |
| `Invalid email` (`ft.InvalidSAMLEmail`) | Email Format Validation | Extracted email claim is malformed or empty. |

## 3. Microsoft Entra ID SAML Attribute Mapping Rules

- **Legacy Mode vs. Explicit `claimMapping`**:
  - Older SSO providers with `"config": {}` use legacy auto-detection across common email claim names (`Email`, `emailAddress`, etc.).
  - Providers created or edited in the modern UI carry `config.claimMapping` (`email` and `username` required; `mobile` optional). **Once `config.claimMapping` is non-empty, legacy auto-fallback is disabled** and TrueWatch matches strictly against the configured attribute keys.
- **Never Enter IdP Source Expressions**: Do **not** enter `user.mail`, `user.displayname`, or `user.userprincipalname` in TrueWatch `claimMapping`. TrueWatch's SAML parser normalizes standard SAML `<Attribute Name="...">` URIs before matching.
- **Normalized Attribute Keys for Entra ID**:
  - **`emailAddress`** ← `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress` (`user.mail`). *Caution:* Users without a mailbox have null `user.mail` and Entra omits this claim completely.
  - **`name`** ← `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name` (`user.userprincipalname`). Even if Entra's UI labels a row `Username` mapped to UPN, Entra emits `claims/name` unless created as a custom claim with an empty namespace — which TrueWatch's SAML parser normalizes to **`name`**.
  - **`givenName` / `surname`** ← `givenname` / `surname`.
  - **`http://schemas.microsoft.com/identity/claims/displayname`** ← `displayname` (kept as full URI; not shortened).
  - **`<CustomClaimName>`** (e.g., `Email`) ← Custom claim added with a **blank Namespace**.
- **Hard Gate vs. Fallback**:
  - `claimMapping.email` is the **hard gate** that triggers `SSO account was not found` when missing/unmatched.
  - If `claimMapping.email` resolves to an allowed `@domain` email and `claimMapping.username` misses, TrueWatch falls back `username` to the extracted email.
  - For admin/contractor/service accounts without mailboxes, map `claimMapping.email` to **`name`** (UPN) instead of `emailAddress`.

## 4. 3-Step Diagnostic & `AuthnRequest` Verification Workflow

1. **OpenAPI Config & Working Member Comparison**:
   - `GET /api/v1/sso/list` — check `uuid`, `idpName`, `status` (`0` = enabled), `memberCount`, `role`, and confirm the workspace region matches your IdP's ACS URL.
   - `GET /api/v1/sso/{sso_uuid}/get` *(redacted)* — verify `config.claimMapping`, `emails` (`emailDomains`), `assertionURL`, `entiryID` *(sic — TrueWatch API field name)*, and cert expiry via `openssl x509 -noout -dates -subject -issuer`.
   - `GET /api/v1/role/{role_uuid}/get` — confirm the default role exists.
   - `GET /api/v1/workspace/members/list?pageIndex=1&pageSize=100` *(contains member PII — redact emails/names before printing)* — inspect `attributes` keys on existing `source == "saml"` members from the same IdP to see the exact normalized keys TrueWatch receives.
2. **SP-Initiated `AuthnRequest` Verification** *(no user password needed)*:
   - Request `GET https://<region>-auth.truewatch.com/saml/login/{sso_uuid}?email=<user_email>` with `allow_redirects=False`.
   - Decode the `SAMLRequest` query parameter (`zlib.decompress(base64.b64decode(saml_req), -15)`) and verify `AssertionConsumerServiceURL` and `<Issuer>` match `assertionURL` and `entiryID` *(sic)*.
   - Confirm the `Location` redirect points to the expected Entra tenant (`https://login.microsoftonline.com/<tenant_id>/saml2?...`) and inspect Entra Sign-in Logs (or any visible `AADSTS*` error code such as `AADSTS700016` / `AADSTS50011`) if the handshake fails.
3. **Remediate & Verify**:
   - Update in TrueWatch UI (**Manage > Member Management > SSO Management > User SSO > Edit**) or via `POST /api/v1/sso/{sso_uuid}/modify` (include full `idpData` XML + required config fields).
   - After user login, re-check `GET /api/v1/sso/list` (`memberCount` incremented) and `GET /api/v1/workspace/members/list`.

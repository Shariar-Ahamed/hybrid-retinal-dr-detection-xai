# PredictRX Retina — Authentication & Authorization Architecture

## 1. Blueprint Stakeholder & Role Matrix (`PredictRX Retina.pdf`)

Permissions extracted strictly from Pages 4–5 and Page 14 of `PredictRX Retina.pdf`:

| Stakeholder (`StakeholderRole`) | Assignment Scope | Blueprint-Specified Responsibilities | Prompt 11 Status / Clarifications Needed |
|---|---|---|---|
| **Super Admin** (`super_admin`) | Global (`users.system_role`) | System management (`Page 5`) | Initial provisioning via CLI (`backend/scripts/create_super_admin.py`); cross-clinic/system management routes deferred to Phase 2. |
| **Clinic Admin** (`clinic_admin`) | Clinic (`clinic_memberships.role`) | Staff and clinic management (`Page 5`) | Clinic membership isolation enforced; clarify whether Clinic Admin may view patient PHI scan records vs strictly staff/clinic admin. |
| **Ophthalmologist** (`ophthalmologist`) | Clinic (`clinic_memberships.role`) | Review and approve reports, AI verification, grade correction, referral workflow (`Pages 4–5`) | Role foundation established; review/approval workflow deferred to next phase. |
| **Technician** (`technician`) | Clinic (`clinic_memberships.role`) | Upload retinal images; explicitly **cannot** give final clinical approval (`Page 5`) | Role foundation established; clarify whether Technician can create/edit patient profiles during intake. |
| **Researcher** (`researcher`) | Platform or Clinic | De-identified research data (`Page 5`) | Role enum supported; clarify whether Researcher cohort access is clinic-scoped or cross-clinic de-identified. |
| **Patient** (`patient`) | Global or Clinic | Own records and reports (`Page 5`) | Public self-registration creates `patient` accounts exclusively; patient portal history/report APIs deferred to next phase. |

---

## 2. Authentication Flow & Session Security

Implemented in `backend/app/core/security.py`, `backend/app/services/auth_service.py`, `backend/app/api/v1/auth.py`, and `frontend/src/components/auth/AuthProvider.tsx`:

1. **Password Security:**
   - Passwords hashed exclusively with **Argon2id** (`argon2.PasswordHasher(type=Type.ID)`).
   - Policy (`validate_password_policy`): 8–128 chars requiring uppercase, lowercase, and numeric digit.
   - Timing protection on login: missing email runs constant-cost `dummy_verify_password()` before returning generic `401 Invalid email or password.`. Disabled accounts reject with `403 account_disabled` only after proving a valid password so attackers cannot enumerate privileged or disabled emails.
2. **HttpOnly Cookie Strategy:**
   - `predictrx_access_token`: Short-lived `HS256` JWT (default `15` min), `HttpOnly=True`, `path=/api/v1`, `SameSite=lax`.
   - `predictrx_refresh_token`: 48-byte random opaque token (default `7` days or `30` days with `remember_me`), `HttpOnly=True`, `path=/api/v1/auth`, `SameSite=lax`. Only its **SHA-256 hash** is stored in `refresh_tokens`.
   - `Secure` flag defaults automatically to `True` when `ENVIRONMENT=production` (or configurable via `AUTH_COOKIE_SECURE` in local HTTP dev).
   - Neither Next.js `localStorage` nor `sessionStorage` stores access tokens, refresh tokens, or client-asserted roles.
3. **Refresh Rotation & Reuse Detection:**
   - `POST /api/v1/auth/refresh` validates double-submit CSRF, revokes the presented token (`revocation_reason="rotated"`), links `replaced_by_id`, and issues a fresh refresh + access + CSRF token pair within the same `family_id`.
   - Replaying an already-revoked refresh token triggers `auth.refresh.reuse_detected`: the entire `family_id` is revoked immediately, cookies are cleared, and HTTP `401` is returned.
4. **Double-Submit CSRF Protection:**
   - Cookie `predictrx_csrf_token` (`HttpOnly=False`, `SameSite=lax`, `path=/`) must match the `X-CSRF-Token` request header via constant-time `hmac.compare_digest` on state-changing cookie requests (`/api/v1/auth/refresh`, `/api/v1/auth/logout`).
5. **Strict CORS Allowlist (`backend/app/core/config.py`):**
   - `http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:8501`, `http://127.0.0.1:8501` with `allow_credentials=True` (no wildcard `*`).

---

## 3. Authentication & RBAC API Contracts (`/api/v1/auth`)

| Method & Path | Auth / CSRF | Description | Key Status Codes |
|---|---|---|---|
| `GET /api/v1/auth/csrf` | Public | Ensures/returns double-submit CSRF cookie + `{ csrf_token }` | `200` |
| `POST /api/v1/auth/register` | Public (`extra="forbid"`) | Creates **Patient** account only; sets HttpOnly cookies + returns `AuthSessionResponse` | `201`, `409`, `422` |
| `POST /api/v1/auth/login` | Public | Authenticates email + password; sets HttpOnly cookies + returns `AuthSessionResponse` | `200`, `401`, `403` |
| `POST /api/v1/auth/refresh` | Refresh Cookie + `X-CSRF-Token` | Rotates refresh token, detects reuse, re-issues cookies | `200`, `401`, `403` |
| `POST /api/v1/auth/logout` | `X-CSRF-Token` | Revokes refresh token family, audits `auth.logout`, clears cookies | `200`, `403` |
| `GET /api/v1/auth/me` | Active User (Access Cookie/Bearer) | Returns sanitized user profile, server-computed `roles`, `clinic_memberships`, `csrf_token` | `200`, `401`, `403` |
| `GET /api/v1/auth/admin/status` | `require_super_admin` | Foundational Super Admin RBAC gate check | `200`, `401`, `403` |
| `GET /api/v1/auth/clinics/{clinic_id}/context` | `require_clinic_membership()` | Verifies active membership in `{clinic_id}`; blocks cross-clinic access | `200`, `401`, `403` |

---

## 4. Privileged Account Provisioning (`backend/scripts/create_super_admin.py`)

- Privileged accounts (`super_admin`, `clinic_admin`, `ophthalmologist`, `technician`, `researcher`) cannot be selected during public registration (`extra="forbid"` rejects unexpected fields with `422`).
- Initial Super Admin must be provisioned manually via CLI (never auto-created on server startup and never using hardcoded passwords):

```powershell
# Interactive secure prompt (recommended)
python -m backend.scripts.create_super_admin --name "Platform Admin" --email "admin@hospital.org"

# Or via environment variable (e.g. CI/deploy bootstrap)
$env:PREDICTRX_ADMIN_PASSWORD="..."
python -m backend.scripts.create_super_admin --name "Platform Admin" --email "admin@hospital.org"
```

- Fails safely (`ProvisioningError`) if any `super_admin` or matching email already exists rather than silently overwriting or escalating credentials.

---

## 5. Existing AI Endpoint Access Policy & Phase 2 Roadmap

- **Current Access Policy (Prompt 11):** Per Prompt 11 Phase 10 scope, existing inference and RAG routes (`/api/v1/health`, `/api/v1/predict`, `/api/v1/clinical-rag/query`, `/api/v1/visual-rag/search`, `/api/v1/analysis`) remain accessible without mandatory authentication so existing Phase 6–10 workflows continue operating seamlessly while patient/scan persistence tables are built.
- **Next-Phase Plan:** When Patient, RetinalScan, AnalysisRecord, and DoctorReview tables are added, `/api/v1/predict`, `/api/v1/analysis`, `/api/v1/clinical-rag/query`, and `/api/v1/visual-rag/search` will require `get_current_active_user` and `require_clinic_membership([ClinicRole.TECHNICIAN, ClinicRole.OPHTHALMOLOGIST])` for clinical scan workflows, and `audit_logs` will record scan access events.

---

## 6. Frontend Auth Integration (`frontend/src/`)

- [auth.ts](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/lib/api/auth.ts): Sends `credentials: "include"` and `X-CSRF-Token` on cookie-authenticated auth requests.
- [AuthProvider.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/components/auth/AuthProvider.tsx): Restores server session via `GET /api/v1/auth/me` (attempting one refresh when CSRF cookie exists), prevents unauthenticated rendering inside [layout.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/app/(dashboard)/layout.tsx) (`ProtectedDashboardGate`), and redirects to `/login?next=...`.
- [login/page.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/app/(public)/login/page.tsx) and [register/page.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/app/(public)/register/page.tsx): Call real `/api/v1/auth/login` and `/api/v1/auth/register` with `useEffect` authenticated redirects away from auth screens.
- [UserMenu.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/components/layout/UserMenu.tsx) and [Topbar.tsx](file:///d:/Desktop/retina/hybrid-retinal-dr-detection-xai/frontend/src/components/layout/Topbar.tsx): Display server-authenticated identity/role and execute real `POST /api/v1/auth/logout`.

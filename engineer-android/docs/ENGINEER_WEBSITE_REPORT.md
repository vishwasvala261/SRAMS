Ran check git branch and commit
Ran find engineer-related files
Ran search for engineer references
Ran search for routes and paths
Analyzed App.jsx:L90-215
Analyzed EngineerLogin.jsx:L1-313
Analyzed inspectionOptions.js:L1-250
Analyzed inspectionOptions.js:L251-363
Analyzed EngineerAuthContext.jsx:L1-86
Analyzed engineerAuthService.js:L1-210
Analyzed inspectionService.js:L1-285
Ran list services and backend files
Analyzed EngineerDashboard.jsx:L1-189
Analyzed NewInspectionSelection.jsx:L1-108
Analyzed EngineerDetails.jsx:L1-200
Analyzed EngineerModulePlaceholder.jsx:L1-96
Analyzed MyInspections.jsx:L1-300
Analyzed MyScheduledInspections.jsx:L1-252
Analyzed EngineerInspectionDetail.jsx:L1-54
Analyzed EngineerNotifications.jsx:L1-186
Analyzed MyInspections.jsx:L301-763
Analyzed NewInspection.jsx:L1-400
Analyzed NewInspection.jsx:L401-800
Analyzed NewInspection.jsx:L801-1250
Analyzed NewInspection.jsx:L1251-1627
Analyzed EngineerSidebar.jsx:L1-150
Analyzed assignmentService.js:L1-250
Analyzed notificationService.js:L1-100
Analyzed EngineerWorkOverview.jsx:L1-88
Analyzed assignmentService.js:L251-316
Analyzed EngineerQuickActions.jsx:L1-55
Analyzed UpcomingInspectionsPanel.jsx:L1-116
Analyzed RecentActivityPanel.jsx:L1-43
Analyzed NotificationsPreviewPanel.jsx:L1-64
Ran list backend route files
Ran search complaints in engineer frontend
Ran search status strings in engineer frontend
Ran search key option terms in engineer frontend
Ran search for attention in src and backend · Exited with code 1
Ran search for complaint in backend · Exited with code 1
Ran list all Flask routes in backend · Exited with code 1
Analyzed engineer_auth_routes.py:L1-162
Analyzed inspection_routes.py:L1-250
Analyzed assignment_routes.py:L1-250
Analyzed app.py:L1-9
Analyzed assignment_routes.py:L251-369
Analyzed InspectionPhotoUploader.jsx:L1-150

**Source branch & commit:** `citizen-android` (`13bc6d9`, `Stage 5: report form (local only)`).

---

### 1. Engineer pages

| Page Path | Component | Purpose | Key Actions |
| :--- | :--- | :--- | :--- |
| `/engineer/login` | [EngineerLogin.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerLogin.jsx) | Authenticate a municipal civil engineer | Enter `departmentId`, `engineerId`, `password`; toggle password; **Login**; **Switch Role** |
| `/engineer`, `/engineer/dashboard` | [EngineerDashboard.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerDashboard.jsx) | Engineer home workspace & overview | **My Profile**, **New Inspection**, **My Inspections**, **Start/Resume Inspection** on pending assignments, **View All** notifications |
| `/engineer/inspections/new` (no query) | [NewInspectionSelection.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/NewInspectionSelection.jsx) | Choose scheduled vs independent inspection | **View Assigned Inspections** (`/engineer/inspections/scheduled`), **Start Independent Inspection** (`/engineer/inspections/form`), **Back to Home** |
| `/engineer/inspections/scheduled` | [MyScheduledInspections.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/MyScheduledInspections.jsx) | Table of department-scheduled assignments | **Start Inspection**, **Detail** (if completed), **Refresh**, **Start Independent Inspection** (empty state) |
| `/engineer/inspections/form` (or `/new?assignment=...` / `?draft=...`) | [NewInspection.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/NewInspection.jsx) | 8-step road inspection wizard (Sections A–H) | **Save Draft**, **Back** / **Next**, jump steps, upload/replace/delete photos, **Submit Inspection** |
| `/engineer/inspections` | [MyInspections.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/MyInspections.jsx) | Manage assignments, drafts, and submitted reports | Filter tabs (`Assigned`, `All Reports`, `Drafts`, `Submitted`), search, **New Inspection**, **Details / Edit** assignment modal (edit road/deadline/reassign), **Start/Resume Inspection**, **Continue Draft**, **Detail** |
| `/engineer/inspections/:id` | [EngineerInspectionDetail.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerInspectionDetail.jsx) | Read-only inspection report view | **Back to My Inspections**, **Retry** on load error |
| `/engineer/notifications` | [EngineerNotifications.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerNotifications.jsx) | View assignment & deadline alerts | **Refresh**, **Mark All as Read**, **Mark Read**, **Open Assignment** |
| `/engineer/profile`, `/engineer/details` | [EngineerDetails.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerDetails.jsx) | View personal and departmental profile | Read-only display of verified personal & professional details |
| `/engineer/assessment`, `/engineer/reports`, `/engineer/complaints`, `/engineer/maintenance` | [EngineerModulePlaceholder.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerModulePlaceholder.jsx) | Unimplemented module placeholders | Shows empty-state message and **Back to Home** button |

*(Note: `MyInspections.jsx` also has an inline **Edit Assignment** modal with fields `roadId`, `roadName`, `location`, `deadline` (`datetime-local`), and `assignedEngineerId` (`<select>` of department peer engineers).)*

---

### 2. Inspection form fields

All form state keys, options, and validation rules are hardcoded in [inspectionOptions.js](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/components/engineer/inspections/inspectionOptions.js) and rendered in [NewInspection.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/NewInspection.jsx). Section A (`inspection_date`, `inspection_time`, `engineer_name`, `engineer_id`, `department_name`) is read-only from `initContext`.

| Form / Payload Field | Section & Type | Options (exact values/labels) | Required |
| :--- | :--- | :--- | :--- |
| `road_id` | B: Text (`maxLength: 64`, disabled if assigned) | — | Yes |
| `road_name` | B: Text (`maxLength: 150`, disabled if assigned) | — | No |
| `road_location` | B: Text (`maxLength: 255`, disabled if assigned) | — | Yes |
| `additional_location_details` | B: Textarea (`maxLength: 500`) | — | No |
| `photographs` (uploaded via photo endpoints) | C: File upload (`.jpg`, `.jpeg`, `.png`, `.webp`, ≤ 5 MB) | Min 5, Max 20 photos | Yes (min 5) |
| `is_damage_present` | D: Radio cards (`true` / `false`, default `null`) | `true` ("Yes — Damage Observed"), `false` ("No — Intact Surface") | Yes |
| `damage_types` | D: Checkboxes (`string[]`) | `Potholes`, `Cracks`, `Surface Deterioration`, `Edge Damage`, `Rutting`, `Uneven Surface`, `Other` | If `is_damage_present === true` |
| `other_damage_type` | D: Text (`maxLength: 150`) | — | If `damage_types` includes `Other` |
| `damage_severity` | D: Radio pills | `Minor`, `Moderate`, `Severe`, `Critical` | If `is_damage_present === true` |
| `damage_remarks` | D: Textarea (`maxLength: 2000`) | — | No |
| `safety_condition` | E: Radio cards | `Safe`, `Unsafe` | Yes |
| `safety_hazards` | E: Checkboxes (`string[]`) | `Poor Visibility`, `Waterlogging`, `Open Drainage`, `Exposed Manholes`, `Dangerous Road Edges`, `Loose Debris`, `Other` | If `safety_condition === 'Unsafe'` |
| `other_safety_hazard` | E: Text (`maxLength: 150`) | — | If `safety_hazards` includes `Other` |
| `safety_remarks` | E: Textarea (`maxLength: 2000`) | — | If `safety_condition === 'Unsafe'` |
| `proposed_maintenance_action` | F: Select dropdown | `Pothole Patching`, `Crack Sealing`, `Surface Resurfacing`, `Road Reconstruction`, `Drainage Repair`, `Immediate Safety Measures`, `Other (Specify)`, `No Maintenance Required` | Yes |
| `other_maintenance_action` | F: Text (`maxLength: 150`) | — | If action is `Other (Specify)` |
| `proposed_maintenance_deadline` | F: Date (`min: inspection_date`) | — | If action ≠ `No Maintenance Required` |
| `maintenance_remarks` | F: Textarea (`maxLength: 2000`) | — | No |
| `recommended_priority` | G: Radio cards | `Immediate` ("Immediate / Emergency"), `High` ("High / Urgent"), `Moderate` ("Moderate / No Urgency"), `Low` ("Low / Routine") | Yes |
| `priority_justification` | G: Textarea (`maxLength: 2000`) | — | Yes (min 5 chars) |

**Attention requirement:** Not present anywhere in `src/` or `backend/`.

**Exact validation messages** (`validateInspectionStep`, `validateInspectionForm`, `validateSelectedImageFiles` in [inspectionOptions.js](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/components/engineer/inspections/inspectionOptions.js#L200-L363)):
- `road_id`: `"Road ID is required."`, `"Enter a valid alphanumeric Road ID."`
- `road_name`: `"Road Name must not exceed 150 characters."`
- `road_location`: `"Road Location is required."`, `"Road Location must be between 3 and 255 characters."`
- `photographs`: `"At least 5 photographs are required before continuing (<n> / 5 uploaded — upload <r> more photograph(s))."`, `"At least 5 road photographs are required for submission (<n>/5 uploaded)."`, `"Maximum 20 photographs can be attached to an inspection."`, `"Only JPG, JPEG, PNG, and WEBP photographs are supported."`, `"Selected image file appears empty."`, `"Each photograph must be 5 MB or smaller."`
- `is_damage_present`: `"Please indicate whether road damage is present."`
- `damage_types` / `other_damage_type` / `damage_severity`: `"Select at least one damage type."`, `"Please specify the other damage type."`, `"Select the overall damage severity."`
- `safety_condition` / `safety_hazards` / `other_safety_hazard` / `safety_remarks`: `"Select Safe or Unsafe for road safety condition."`, `"Select at least one safety hazard."`, `"Please specify the other safety hazard."`, `"Safety remarks are required when the road is marked Unsafe."`
- `proposed_maintenance_action` / `other_maintenance_action` / `proposed_maintenance_deadline`: `"Proposed Maintenance Action is required."`, `"Please specify the proposed maintenance action."`, `"Proposed Maintenance Deadline is required."`, `"Proposed Maintenance Deadline cannot be earlier than the inspection date."`
- `recommended_priority` / `priority_justification`: `"Recommended Priority is required."`, `"Priority Justification is required."`, `"Please provide a clear justification for the selected priority."`

---

### 3. Status list

There are **no complaint statuses** on engineer pages (`/engineer/complaints` is a static placeholder). The statuses used across engineer pages are:
- **Inspection report statuses:** `DRAFT` (`MyInspections.jsx`, `NewInspection.jsx`), `SUBMITTED` (`EngineerDashboard.jsx`, `MyInspections.jsx`, `NewInspection.jsx`).
- **Assignment statuses:** `Pending` (`EngineerDashboard.jsx`, `MyInspections.jsx`, `MyScheduledInspections.jsx`, `UpcomingInspectionsPanel.jsx`), `Completed` (`MyScheduledInspections.jsx`, `UpcomingInspectionsPanel.jsx`, `MyInspections.jsx`), and UI-derived `In Progress` (`MyScheduledInspections.jsx` when `active_draft_id` or `started_at` exists).
- **Assignment deadline statuses:** `Upcoming`, `On Time`, `Missed` (`MyInspections.jsx`, `MyScheduledInspections.jsx`, `UpcomingInspectionsPanel.jsx`).

---

### 4. Engineer login & workflow

- **Login page:** `/engineer/login` ([EngineerLogin.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/pages/engineer/EngineerLogin.jsx)) with required fields `departmentId` (`"Department ID"`), `engineerId` (`"Engineer ID"`), and `password` (`"Password"`).
- **Validation messages:** `"Department ID is required."`, `"Enter a valid alphanumeric Department ID."`, `"Engineer ID is required."`, `"Enter a valid alphanumeric Engineer ID."`, `"Password is required."`
- **API call:** `POST /api/engineer/auth/login` sending JSON `{ department_id, engineer_id, password }`.
- **Session & stored state:** Sets an HTTP-only session cookie, keeps `csrf_token` in memory ([engineerAuthService.js](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/services/engineerAuthService.js)), and stores `engineer` (including `engineer_id`, `full_name`, `designation`, `department_id`, `department_name`, `state`, `district`, etc.) and `session` in React context ([EngineerAuthContext.jsx](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/src/context/EngineerAuthContext.jsx)).
- **Workflow (from code routes/buttons):**
  1. Log in at `/engineer/login` → redirected to `/engineer/dashboard`.
  2. Click **New Inspection** → `/engineer/inspections/new` (choose **View Assigned Inspections** → `/engineer/inspections/scheduled`, or **Start Independent Inspection** → `/engineer/inspections/form`), or start an assigned inspection directly from `/engineer/dashboard` or `/engineer/inspections`.
  3. Complete Sections A–G sequentially (optionally clicking **Save Draft** at any time), review in Section H, click **Submit Inspection**, and confirm in the modal (**Confirm & Submit**).

---

### 5. Backend calls: exists or missing

All engineer API calls in `src/services/` match routes in [engineer_auth_routes.py](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/backend/app/routes/engineer_auth_routes.py), [inspection_routes.py](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/backend/app/routes/inspection_routes.py), and [assignment_routes.py](file:///C:/Users/susha/Desktop/SRAMS%20COMPLETE/backend/app/routes/assignment_routes.py):

| Method & URL | Parameters / Body Fields | Backend Status |
| :--- | :--- | :--- |
| `POST /api/engineer/auth/login` | Body: `department_id`, `engineer_id`, `password` | **EXISTS** |
| `GET /api/engineer/auth/me` | Session cookie | **EXISTS** |
| `POST /api/engineer/auth/logout` | Header: `X-CSRF-Token` | **EXISTS** |
| `GET /api/engineer/details` | Session cookie | **EXISTS** |
| `GET /api/engineer/inspections/init` | Query: `assignment_id` (optional) | **EXISTS** |
| `GET /api/engineer/inspections/road-status` | Query: `road_id` | **EXISTS** |
| `GET /api/engineer/inspections` | Query: `status` (optional) | **EXISTS** |
| `GET /api/engineer/inspections/:id` | Path: `inspection_id` | **EXISTS** |
| `POST /api/engineer/inspections/draft` | Body: `inspection_id` (opt), `assignment_id` (opt), + all form fields | **EXISTS** |
| `POST /api/engineer/inspections/:id/photos` | Multipart form: `photographs` | **EXISTS** |
| `PUT /api/engineer/inspections/:id/photos/:photoId` | Multipart form: `photograph` | **EXISTS** |
| `DELETE /api/engineer/inspections/:id/photos/:photoId` | Path: `inspection_id`, `photo_id` | **EXISTS** |
| `POST /api/engineer/inspections/:id/submit` | Body: `assignment_id` (opt) + all form fields | **EXISTS** |
| `GET /api/engineer/inspections/assignments` | Session cookie | **EXISTS** |
| `GET /api/engineer/inspections/assignments/department-engineers` | Session cookie | **EXISTS** |
| `GET /api/engineer/inspections/assignments/:id` | Path: `assignment_id` | **EXISTS** |
| `PATCH /api/engineer/inspections/assignments/:id` | Body: `road_id`, `road_name`, `location`, `deadline`, `assigned_engineer_id` | **EXISTS** |
| `POST /api/engineer/inspections/assignments/:id/start` | Body: `{}` | **EXISTS** |
| `GET /api/engineer/notifications` | Session cookie | **EXISTS** |
| `PATCH /api/engineer/notifications/:id/read` | Path: `notification_id` | **EXISTS** |
| `PATCH /api/engineer/notifications/read-all` | Header: `X-CSRF-Token` | **EXISTS** |
| Engineer complaints / assessment / maintenance / reports APIs | — | **MISSING** (no routes in `backend/app/routes/`) |

---

### 6. Differences between the notebook and the website

- **Unable to verify against the notebook:** The handwritten notebook is not present in this repository, so a direct field-by-field comparison cannot be performed here.
- **Website-only observation:** The website does **not** have an `attention requirement` field, and has **no** complaint management screens or APIs for engineers (`/engineer/complaints` is a placeholder).

---

### 7. Blockers and who must act

1. **Notebook comparison:** Provide the handwritten notebook field list to reconcile any differences (such as `attention requirement`) before finalizing the Android inspection form. *(Product / Project Owner)*
2. **Citizen Complaints & Maintenance modules:** `/engineer/complaints`, `/engineer/assessment`, `/engineer/reports`, and `/engineer/maintenance` are placeholders with no backend routes. Confirm whether the Engineer Android app should omit these or wait for backend/website implementation. *(Backend + Product Owner)*
3. **Android auth mechanism:** The website uses HTTP-only cookies + CSRF tokens with `Origin` checks (`allowed_origins`). Confirm whether the Android client will use cookie-based session auth or needs token-based auth support on the backend. *(Backend Lead)*
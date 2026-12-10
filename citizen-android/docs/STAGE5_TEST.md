# Stage 5 Testing Checklist (Report Form — Local Only)

> Note: `departmentId` and `departmentName` stay `null` in Stage 5 and will be filled in Stage 6 once `GET /api/departments` is wired.

1. **Problem type & duration validation:** On Step 2 (`Details`), confirm **Continue to location** is disabled until both a problem type and a duration are selected.
2. **Description 300-character limit:** Type into the description field and confirm the counter updates and stops input at `300 / 300`.
3. **Location permission & denial fallback:** Open Step 3 (`Location`). Confirm location permission is requested only when this step opens, with a plain-language explanation. Deny permission and confirm **Place pin manually (Preview)** on the placeholder card still stores test coordinates (`locationSource = "placeholder_test"`).
4. **Review summary:** On Step 4 (`Review`), confirm every entered value is displayed (department pending notice, photo count, problem type, duration, description, location, and Draft ID).
5. **Edit buttons preserve values:** Tap **Edit** on each section, confirm it returns to the corresponding step (`department`, `report/photos`, `report/details`, `report/location`), and confirm all entered values remain.
6. **Rotation & app restart persistence:** Rotate the device and force-close/reopen the app mid-form. Confirm all draft fields remain persisted in DataStore.
7. **Contact sharing default:** Confirm **Share contact details** starts **OFF** (`false`).
8. **Disabled Submit:** Confirm the Submit button is visible, disabled, labeled `"Submission available in the next stage"`, and makes no network calls.
9. **`report_uuid` stability:** Note the Draft ID (`report_uuid`) on Review, edit fields, and restart the app. Confirm `report_uuid` stays identical.

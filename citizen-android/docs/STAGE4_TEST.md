# Stage 4 Testing Checklist (Photo Management — Local Only)

> Note: In Stage 3, **Confirm & continue** on `Select Department` stays disabled until `GET /api/departments` is implemented in Stage 6. To test `report/photos` directly on an emulator or device, navigate to `Routes.REPORT_PHOTOS` (e.g., via a temporary preview entry or Android Studio's Navigation/startDestination).

1. **Camera capture:** Open Step 1 (`Photos`), grant camera permission, and take a photo with the emulator camera. Confirm it appears as a preview.
2. **Gallery picker:** Tap **Gallery** and pick a JPEG or PNG photo. Confirm it appears as a preview.
3. **Max 3 limit:** Add three photos total. Confirm both **Camera** and **Gallery** add buttons become disabled (`3 / 3`).
4. **Remove photo:** Tap the remove (`X`) button on one photo. Confirm the photo is removed and the add buttons re-enable.
5. **Rotation persistence:** Rotate the device/emulator. Confirm the selected photos remain.
6. **App restart persistence:** Force-close and reopen the app, then return to Step 1 (`Photos`). Confirm the draft photos remain from DataStore.
7. **Camera permission denial:** Deny camera permission when prompted. Confirm a plain-language message is shown and the **Gallery** button still works.
8. **File size & EXIF check:** Inspect the processed JPEG in `cache/report_photos/` (via Device Explorer or `adb shell`) and confirm it is under 2 MB (`<= 2,097,152` bytes), longest side `<= 1600 px`, and contains no GPS EXIF tags.

package com.srams.app.citizen.data.local

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.doublePreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.srams.app.citizen.data.mock.ProblemDuration
import com.srams.app.citizen.data.mock.ProblemType
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File
import java.util.UUID

private val Context.reportDraftDataStore by preferencesDataStore(name = "srams_report_draft")
private val KEY_DRAFT_PHOTO_PATHS = stringPreferencesKey("draft_photo_paths")
private val KEY_REPORT_UUID = stringPreferencesKey("draft_report_uuid")
private val KEY_PROBLEM_TYPE = stringPreferencesKey("draft_problem_type")
private val KEY_PROBLEM_DURATION = stringPreferencesKey("draft_problem_duration")
private val KEY_DESCRIPTION = stringPreferencesKey("draft_description")
private val KEY_LATITUDE = doublePreferencesKey("draft_latitude")
private val KEY_LONGITUDE = doublePreferencesKey("draft_longitude")
private val KEY_ACCURACY_M = floatPreferencesKey("draft_location_accuracy_m")
private val KEY_LOCATION_SOURCE = stringPreferencesKey("draft_location_source")
private val KEY_SHARE_CONTACT = booleanPreferencesKey("draft_share_contact")

class ReportDraftStore(private val appContext: Context) {

    private val json = Json

    val photoPathsFlow: Flow<List<String>> = appContext.reportDraftDataStore.data.map { prefs ->
        decodeList(prefs[KEY_DRAFT_PHOTO_PATHS]).filter { File(it).exists() }
    }

    val draftFlow: Flow<ReportDraft> = appContext.reportDraftDataStore.data.map { prefs ->
        ReportDraft(
            reportUuid = prefs[KEY_REPORT_UUID].orEmpty(),
            // Stage 6 fills departmentId and departmentName once GET /api/departments is wired
            departmentId = null,
            departmentName = null,
            photoPaths = decodeList(prefs[KEY_DRAFT_PHOTO_PATHS]).filter { File(it).exists() },
            problemType = prefs[KEY_PROBLEM_TYPE]?.let { code ->
                ProblemType.entries.firstOrNull { it.code == code }
            },
            problemDuration = prefs[KEY_PROBLEM_DURATION]?.let { code ->
                ProblemDuration.entries.firstOrNull { it.code == code }
            },
            description = prefs[KEY_DESCRIPTION].orEmpty(),
            latitude = prefs[KEY_LATITUDE],
            longitude = prefs[KEY_LONGITUDE],
            locationAccuracyM = prefs[KEY_ACCURACY_M],
            locationSource = prefs[KEY_LOCATION_SOURCE],
            roadId = null,
            shareContact = prefs[KEY_SHARE_CONTACT] ?: false
        )
    }

    suspend fun ensureReportUuid() {
        appContext.reportDraftDataStore.edit { prefs ->
            if (prefs[KEY_REPORT_UUID].isNullOrBlank()) {
                prefs[KEY_REPORT_UUID] = UUID.randomUUID().toString()
            }
        }
    }

    suspend fun updateProblemType(type: ProblemType) {
        appContext.reportDraftDataStore.edit { it[KEY_PROBLEM_TYPE] = type.code }
    }

    suspend fun updateProblemDuration(duration: ProblemDuration) {
        appContext.reportDraftDataStore.edit { it[KEY_PROBLEM_DURATION] = duration.code }
    }

    suspend fun updateDescription(text: String) {
        appContext.reportDraftDataStore.edit { it[KEY_DESCRIPTION] = text.take(300) }
    }

    suspend fun updateLocation(
        latitude: Double,
        longitude: Double,
        accuracyM: Float,
        source: String
    ) {
        appContext.reportDraftDataStore.edit { prefs ->
            prefs[KEY_LATITUDE] = latitude
            prefs[KEY_LONGITUDE] = longitude
            prefs[KEY_ACCURACY_M] = accuracyM
            prefs[KEY_LOCATION_SOURCE] = source
        }
    }

    suspend fun updateShareContact(enabled: Boolean) {
        appContext.reportDraftDataStore.edit { it[KEY_SHARE_CONTACT] = enabled }
    }

    suspend fun addPhotoPath(path: String) {
        appContext.reportDraftDataStore.edit { prefs ->
            val current = decodeList(prefs[KEY_DRAFT_PHOTO_PATHS])
            if (current.size < 3 && path !in current) {
                prefs[KEY_DRAFT_PHOTO_PATHS] = json.encodeToString(current + path)
            }
        }
    }

    suspend fun removePhotoPath(path: String) {
        appContext.reportDraftDataStore.edit { prefs ->
            val updated = decodeList(prefs[KEY_DRAFT_PHOTO_PATHS]).filterNot { it == path }
            prefs[KEY_DRAFT_PHOTO_PATHS] = json.encodeToString(updated)
        }
        withContext(Dispatchers.IO) {
            File(path).delete()
        }
    }

    /**
     * Cleanup hook for draft discard or after Stage 6 report submission succeeds.
     */
    suspend fun clearDraftPhotos() {
        appContext.reportDraftDataStore.edit { prefs ->
            prefs.remove(KEY_DRAFT_PHOTO_PATHS)
        }
        withContext(Dispatchers.IO) {
            File(appContext.cacheDir, "report_photos").deleteRecursively()
            File(appContext.cacheDir, "camera_temp").deleteRecursively()
        }
    }

    suspend fun clearDraft() {
        appContext.reportDraftDataStore.edit { it.clear() }
        withContext(Dispatchers.IO) {
            File(appContext.cacheDir, "report_photos").deleteRecursively()
            File(appContext.cacheDir, "camera_temp").deleteRecursively()
        }
    }

    private fun decodeList(raw: String?): List<String> {
        if (raw.isNullOrBlank()) return emptyList()
        return runCatching { json.decodeFromString<List<String>>(raw) }.getOrDefault(emptyList())
    }
}

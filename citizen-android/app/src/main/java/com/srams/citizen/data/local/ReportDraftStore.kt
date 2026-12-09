package com.srams.citizen.data.local

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File

private val Context.reportDraftDataStore by preferencesDataStore(name = "srams_report_draft")
private val KEY_DRAFT_PHOTO_PATHS = stringPreferencesKey("draft_photo_paths")

class ReportDraftStore(private val appContext: Context) {

    private val json = Json

    val photoPathsFlow: Flow<List<String>> = appContext.reportDraftDataStore.data.map { prefs ->
        val raw = prefs[KEY_DRAFT_PHOTO_PATHS].orEmpty()
        if (raw.isBlank()) {
            emptyList()
        } else {
            runCatching { json.decodeFromString<List<String>>(raw) }
                .getOrDefault(emptyList())
                .filter { File(it).exists() }
        }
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

    private fun decodeList(raw: String?): List<String> {
        if (raw.isNullOrBlank()) return emptyList()
        return runCatching { json.decodeFromString<List<String>>(raw) }.getOrDefault(emptyList())
    }
}

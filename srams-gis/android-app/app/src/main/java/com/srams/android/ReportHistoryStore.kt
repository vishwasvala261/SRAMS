package com.srams.android

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

data class SavedCitizenReport(
    val reportId: String,
    val segmentId: String?,
    val issueType: String?,
    val latitude: Double,
    val longitude: Double,
    val matchingStatus: String,
    val privacyStatus: String,
    val submittedAt: String
)

/**
 * Local `SharedPreferences` persistence for citizen-submitted SRAMS road reports so users can
 * review submission history and refresh live backend matching/privacy statuses across restarts.
 */
class ReportHistoryStore(context: Context) {

    private val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun saveOrUpdate(entry: SavedCitizenReport) {
        val current = listRecent().filterNot { it.reportId == entry.reportId }.toMutableList()
        current.add(0, entry)
        val trimmed = current.take(MAX_RECORDS)
        val arr = JSONArray()
        trimmed.forEach { item ->
            arr.put(
                JSONObject()
                    .put("report_id", item.reportId)
                    .put("segment_id", item.segmentId ?: JSONObject.NULL)
                    .put("issue_type", item.issueType ?: JSONObject.NULL)
                    .put("latitude", item.latitude)
                    .put("longitude", item.longitude)
                    .put("matching_status", item.matchingStatus)
                    .put("privacy_status", item.privacyStatus)
                    .put("submitted_at", item.submittedAt)
            )
        }
        prefs.edit().putString(KEY_REPORTS, arr.toString()).apply()
    }

    fun listRecent(): List<SavedCitizenReport> {
        val raw = prefs.getString(KEY_REPORTS, null) ?: return emptyList()
        return runCatching {
            val arr = JSONArray(raw)
            (0 until arr.length()).map { i ->
                val obj = arr.getJSONObject(i)
                SavedCitizenReport(
                    reportId = obj.getString("report_id"),
                    segmentId = obj.optString("segment_id", "").ifEmpty { null },
                    issueType = obj.optString("issue_type", "").ifEmpty { null },
                    latitude = obj.optDouble("latitude", 0.0),
                    longitude = obj.optDouble("longitude", 0.0),
                    matchingStatus = obj.optString("matching_status", "received"),
                    privacyStatus = obj.optString("privacy_status", "pending"),
                    submittedAt = obj.optString("submitted_at", "")
                )
            }
        }.getOrDefault(emptyList())
    }

    companion object {
        private const val PREFS_NAME = "srams_citizen_report_history"
        private const val KEY_REPORTS = "recent_reports"
        private const val MAX_RECORDS = 25
    }
}

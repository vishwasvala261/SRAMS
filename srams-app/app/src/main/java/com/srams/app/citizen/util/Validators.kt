package com.srams.app.citizen.util

import com.srams.app.citizen.data.local.ReportDraft
import com.srams.app.citizen.data.mock.ProblemDuration
import com.srams.app.citizen.data.mock.ProblemType

object Validators {
    const val MAX_DESCRIPTION_LENGTH = 300
    val VALID_LOCATION_SOURCES = setOf("gps_confirmed", "placeholder_test")

    fun validatePhotos(paths: List<String>): String? =
        if (paths.size in 1..3) null else "Please add between 1 and 3 photos."

    fun validateProblemType(type: ProblemType?): String? =
        if (type != null) null else "Please select a problem type."

    fun validateDuration(duration: ProblemDuration?): String? =
        if (duration != null) null else "Please select how long the issue has existed."

    fun validateDescription(text: String): String? =
        if (text.length <= MAX_DESCRIPTION_LENGTH) null else "Description must be 300 characters or less."

    fun validateLocation(latitude: Double?, longitude: Double?, source: String?): String? =
        if (latitude != null && longitude != null && source in VALID_LOCATION_SOURCES) {
            null
        } else {
            "Please capture or place the road location."
        }

    fun isDetailsValid(type: ProblemType?, duration: ProblemDuration?, description: String): Boolean =
        validateProblemType(type) == null &&
            validateDuration(duration) == null &&
            validateDescription(description) == null

    fun reviewValidationErrors(draft: ReportDraft): List<String> = listOfNotNull(
        validatePhotos(draft.photoPaths),
        validateProblemType(draft.problemType),
        validateDuration(draft.problemDuration),
        validateDescription(draft.description),
        validateLocation(draft.latitude, draft.longitude, draft.locationSource)
    )

    fun isReviewReady(draft: ReportDraft): Boolean = reviewValidationErrors(draft).isEmpty()
}

package com.srams.app.citizen.data.local

import com.srams.app.citizen.data.mock.ProblemDuration
import com.srams.app.citizen.data.mock.ProblemType

/**
 * Persistent local draft for the citizen road report wizard.
 * Stage 6 populates [departmentId] and [departmentName] once GET /api/departments is wired.
 */
data class ReportDraft(
    val reportUuid: String = "",
    val departmentId: String? = null,
    val departmentName: String? = null,
    val photoPaths: List<String> = emptyList(),
    val problemType: ProblemType? = null,
    val problemDuration: ProblemDuration? = null,
    val description: String = "",
    val latitude: Double? = null,
    val longitude: Double? = null,
    val locationAccuracyM: Float? = null,
    val locationSource: String? = null,
    val roadId: String? = null,
    val shareContact: Boolean = false
)

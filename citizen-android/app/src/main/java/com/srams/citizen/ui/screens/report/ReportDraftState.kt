package com.srams.citizen.ui.screens.report

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.srams.citizen.data.mock.ProblemDuration
import com.srams.citizen.data.mock.ProblemType
import com.srams.citizen.data.mock.SampleData

/**
 * In-memory UI preview state for the Stage 2 report wizard.
 * Replaced by persistent DataStore drafts and ViewModel in Stage 5.
 */
class ReportDraftState {
    var departmentName by mutableStateOf(SampleData.departments.first().name)
    val photos = mutableStateListOf(SampleData.sampleReportPhotos.first())
    var problemType by mutableStateOf<ProblemType?>(ProblemType.POTHOLE)
    var duration by mutableStateOf<ProblemDuration?>(ProblemDuration.ONE_TO_SEVEN_DAYS)
    var description by mutableStateOf("")
    var locationSummary by mutableStateOf("Near Sector 14 Main Market (Sample Pin)")
    var shareContact by mutableStateOf(false)
}

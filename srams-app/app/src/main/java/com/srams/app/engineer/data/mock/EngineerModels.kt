package com.srams.app.engineer.data.mock

sealed interface UiState<out T> {
    data object Loading : UiState<Nothing>
    data class Empty(val title: String, val message: String) : UiState<Nothing>
    data class Success<T>(val data: T) : UiState<T>
    data class Error(val message: String) : UiState<Nothing>
}

data class EngineerProfile(
    val engineerId: String,
    val fullName: String,
    val designation: String,
    val departmentId: String,
    val departmentName: String,
    val state: String,
    val district: String,
    val dateOfBirth: String,
    val mobileNumber: String,
    val email: String,
    val joiningDate: String,
    val qualification: String
)

data class InspectionAssignment(
    val assignmentId: String,
    val roadId: String,
    val roadName: String,
    val location: String,
    val deadlineDisplay: String,
    val deadlineInput: String,
    val status: String,
    val deadlineStatus: String,
    val activeDraftId: String? = null,
    val startedAt: String? = null,
    val completedReportId: String? = null,
    val assignedEngineerId: String = ""
)

data class InspectionSummary(
    val inspectionId: String,
    val assignmentId: String? = null,
    val roadId: String,
    val roadName: String,
    val roadLocation: String,
    val status: String,
    val inspectionDate: String,
    val inspectionTime: String,
    val photoCount: Int,
    val recommendedPriority: String? = null
)

data class EngineerNotification(
    val notificationId: String,
    val title: String,
    val message: String,
    val timestamp: String,
    val unread: Boolean,
    val actionUrl: String? = null
)

data class RecentActivityItem(
    val id: String,
    val title: String,
    val detail: String,
    val timestamp: String
)

package com.srams.app.engineer.ui.screens.dashboard

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.engineer.data.api.ApiListResult
import com.srams.app.engineer.data.api.EngineerAssignmentsResult
import com.srams.app.engineer.data.api.EngineerAuthClient
import com.srams.app.engineer.data.api.EngineerDashboardClient
import com.srams.app.engineer.data.api.EngineerDetailsResult
import com.srams.app.engineer.data.api.EngineerInspectionsClient
import com.srams.app.engineer.data.api.EngineerProfileDto
import com.srams.app.engineer.data.api.EngineerSessionStore
import com.srams.app.engineer.data.mock.EngineerNotification
import com.srams.app.engineer.data.mock.EngineerProfile
import com.srams.app.engineer.data.mock.InspectionAssignment
import com.srams.app.engineer.data.mock.RecentActivityItem
import com.srams.app.engineer.data.mock.UiState
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class DashboardData(
    val profile: EngineerProfile,
    val assignedCount: Int,
    val pendingCount: Int,
    val submittedCount: Int,
    val upcomingInspections: List<InspectionAssignment>,
    val recentActivities: List<RecentActivityItem>,
    val notifications: List<EngineerNotification>
)

private fun EngineerProfileDto.toDomain() = EngineerProfile(
    engineerId = engineerId,
    fullName = fullName,
    designation = designation,
    departmentId = departmentId,
    departmentName = departmentName,
    state = state,
    district = district,
    dateOfBirth = dateOfBirth,
    mobileNumber = mobileNumber,
    email = email,
    joiningDate = joiningDate,
    qualification = qualification
)

class EngineerDashboardViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<DashboardData>>(UiState.Loading)
    val uiState: StateFlow<UiState<DashboardData>> = _uiState.asStateFlow()

    private val _unauthorized = MutableStateFlow(false)
    val unauthorized: StateFlow<Boolean> = _unauthorized.asStateFlow()

    init {
        loadDashboard()
    }

    fun refresh() = loadDashboard(showLoading = _uiState.value !is UiState.Success)

    fun loadDashboard(showLoading: Boolean = true) {
        if (showLoading) _uiState.value = UiState.Loading
        viewModelScope.launch {
            val detailsDeferred = async { EngineerAuthClient.fetchDetails() }
            val asgnDeferred = async { EngineerInspectionsClient.listAssignments() }
            val inspDeferred = async { EngineerDashboardClient.listInspections() }
            val notifDeferred = async { EngineerDashboardClient.listNotifications() }

            val detailsRes = detailsDeferred.await()
            val asgnRes = asgnDeferred.await()
            val inspRes = inspDeferred.await()
            val notifRes = notifDeferred.await()

            if (detailsRes is EngineerDetailsResult.Unauthorized ||
                asgnRes is EngineerAssignmentsResult.Unauthorized ||
                inspRes is ApiListResult.Unauthorized ||
                notifRes is ApiListResult.Unauthorized
            ) {
                _unauthorized.value = true
                return@launch
            }

            val profileDto = (detailsRes as? EngineerDetailsResult.Success)?.profile
                ?: EngineerSessionStore.engineer
            if (profileDto == null) {
                _unauthorized.value = true
                return@launch
            }

            val assignments = (asgnRes as? EngineerAssignmentsResult.Success)?.assignments.orEmpty()
            val pending = assignments.filter { it.status == "Pending" }
            val inspections = (inspRes as? ApiListResult.Success)?.items.orEmpty()
            val notifications = (notifRes as? ApiListResult.Success)?.items.orEmpty()
            val activities = notifications.take(4).map { note ->
                RecentActivityItem(
                    id = note.notificationId,
                    title = note.title,
                    detail = note.message,
                    timestamp = note.timestamp
                )
            }

            _uiState.value = UiState.Success(
                DashboardData(
                    profile = profileDto.toDomain(),
                    assignedCount = assignments.size,
                    pendingCount = pending.size,
                    submittedCount = inspections.count { it.status == "SUBMITTED" },
                    upcomingInspections = pending,
                    recentActivities = activities,
                    notifications = notifications
                )
            )
        }
    }
}

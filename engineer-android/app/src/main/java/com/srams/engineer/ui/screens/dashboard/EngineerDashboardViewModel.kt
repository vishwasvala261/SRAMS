package com.srams.engineer.ui.screens.dashboard

import androidx.lifecycle.ViewModel
import com.srams.engineer.data.mock.EngineerNotification
import com.srams.engineer.data.mock.EngineerProfile
import com.srams.engineer.data.mock.InspectionAssignment
import com.srams.engineer.data.mock.MockEngineerData
import com.srams.engineer.data.mock.RecentActivityItem
import com.srams.engineer.data.mock.UiState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class DashboardData(
    val profile: EngineerProfile,
    val assignedCount: Int,
    val pendingCount: Int,
    val submittedCount: Int,
    val upcomingInspections: List<InspectionAssignment>,
    val recentActivities: List<RecentActivityItem>,
    val notifications: List<EngineerNotification>
)

class EngineerDashboardViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<DashboardData>>(UiState.Loading)
    val uiState: StateFlow<UiState<DashboardData>> = _uiState.asStateFlow()

    init {
        loadDashboard()
    }

    fun loadDashboard() {
        val assignments = MockEngineerData.assignments
        val pending = assignments.filter { it.status == "Pending" }
        val submittedCount = MockEngineerData.inspections.count { it.status == "SUBMITTED" }
        val notifications = MockEngineerData.notifications
        val activities = MockEngineerData.recentActivities

        _uiState.value = UiState.Success(
            DashboardData(
                profile = MockEngineerData.profile,
                assignedCount = assignments.size,
                pendingCount = pending.size,
                submittedCount = submittedCount,
                upcomingInspections = pending,
                recentActivities = activities,
                notifications = notifications
            )
        )
    }
}

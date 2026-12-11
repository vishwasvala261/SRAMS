package com.srams.app.engineer.ui.screens.inspections

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.srams.app.engineer.data.api.ApiListResult
import com.srams.app.engineer.data.api.EngineerAssignmentsResult
import com.srams.app.engineer.data.api.EngineerDashboardClient
import com.srams.app.engineer.data.api.EngineerInspectionsClient
import com.srams.app.engineer.data.mock.InspectionAssignment
import com.srams.app.engineer.data.mock.InspectionSummary
import com.srams.app.engineer.data.mock.UiState
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class InspectionsTab { ASSIGNMENTS, ALL, DRAFT, SUBMITTED }

data class MyInspectionsData(
    val assignments: List<InspectionAssignment>,
    val inspections: List<InspectionSummary>,
    val activeTab: InspectionsTab = InspectionsTab.ASSIGNMENTS,
    val searchQuery: String = ""
)

class MyInspectionsViewModel : ViewModel() {
    private val _uiState = MutableStateFlow<UiState<MyInspectionsData>>(UiState.Loading)
    val uiState: StateFlow<UiState<MyInspectionsData>> = _uiState.asStateFlow()

    private val _unauthorized = MutableStateFlow(false)
    val unauthorized: StateFlow<Boolean> = _unauthorized.asStateFlow()

    init {
        loadData()
    }

    fun loadData() {
        _uiState.value = UiState.Loading
        viewModelScope.launch {
            val asgnDeferred = async { EngineerInspectionsClient.listAssignments() }
            val inspDeferred = async { EngineerDashboardClient.listInspections() }
            val res = asgnDeferred.await()
            val inspRes = inspDeferred.await()

            if (res is EngineerAssignmentsResult.Unauthorized || inspRes is ApiListResult.Unauthorized) {
                _unauthorized.value = true
                return@launch
            }
            if (res is EngineerAssignmentsResult.Failure) {
                _uiState.value = UiState.Error(res.message)
                return@launch
            }
            val assignments = (res as? EngineerAssignmentsResult.Success)?.assignments.orEmpty()
            val inspections = (inspRes as? ApiListResult.Success)?.items.orEmpty()
            if (assignments.isEmpty() && inspections.isEmpty()) {
                _uiState.value = UiState.Empty(
                    title = "No scheduled inspections assigned",
                    message = "Department inspections assigned to you by an administrator will appear here. You can still start an independent inspection anytime."
                )
            } else {
                _uiState.value = UiState.Success(
                    MyInspectionsData(assignments = assignments, inspections = inspections)
                )
            }
        }
    }

    fun onTabSelected(tab: InspectionsTab) {
        _uiState.update { state ->
            if (state is UiState.Success) state.copy(data = state.data.copy(activeTab = tab))
            else state
        }
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { state ->
            if (state is UiState.Success) state.copy(data = state.data.copy(searchQuery = query))
            else state
        }
    }
}
